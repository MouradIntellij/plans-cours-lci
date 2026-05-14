from copy import deepcopy
from io import BytesIO
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from openpyxl import Workbook
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib import colors

from .models import (
    ApprovalAction,
    ApprovalStep,
    Assessment,
    AuditLog,
    BatchOperation,
    BatchOperationItem,
    Course,
    CoursePlan,
    CoursePlanVersion,
    OfficialSignature,
    Program,
)


DEFAULT_SECTION_KEYS = [
    "course_contribution",
    "course_situation",
    "course_scope",
    "competency_context",
    "general_performance_criteria",
    "competency_elements",
    "main_topics",
    "learning_activities",
    "formative_evaluation",
    "assessments_notes",
    "student_commitment",
    "teacher_commitment",
    "language_requirements",
    "attendance_policy",
    "plagiarism_policy",
    "late_work_policy",
    "classroom_rules",
    "mandatory_material",
    "bibliography",
    "generative_ai_clause",
    "direction_approval",
]


def build_initial_content(plan):
    content = {
        "course_contribution": "",
        "course_situation": "",
        "course_scope": "",
        "competency_context": plan.offering.course.competencies,
        "general_performance_criteria": "",
        "competency_elements": "",
        "main_topics": "",
        "learning_activities": "",
        "formative_evaluation": "",
        "assessments_notes": "",
        "student_commitment": "",
        "teacher_commitment": "",
        "language_requirements": "",
        "attendance_policy": "",
        "plagiarism_policy": "",
        "late_work_policy": "",
        "classroom_rules": "",
        "mandatory_material": "",
        "bibliography": "",
        "generative_ai_clause": "Utilisation de l'IA generative a preciser selon les consignes du cours.",
        "direction_approval": "",
    }
    for section in plan.template.sections.all():
        content.setdefault(section.key, "")
    return content


@transaction.atomic
def create_initial_version(plan, author):
    version = CoursePlanVersion.objects.create(
        plan=plan,
        number=1,
        author=author,
        content=build_initial_content(plan),
        change_summary="Creation du plan de cours",
    )
    plan.current_version = version
    plan.save(update_fields=["current_version", "updated_at"])
    AuditLog.objects.create(
        plan=plan,
        version=version,
        actor=author,
        section="plan",
        action="creation",
        new_value=f"Version {version.number}",
    )
    return version


def validate_assessment_total(assessments):
    total = sum((Decimal(str(item.get("percentage") or 0)) for item in assessments), Decimal("0"))
    if total != Decimal("100"):
        return False, total
    return True, total


@transaction.atomic
def save_new_version(plan, author, content, assessments=None, summary="Mise a jour"):
    previous = plan.current_version
    number = (previous.number + 1) if previous else 1
    version = CoursePlanVersion.objects.create(
        plan=plan,
        number=number,
        author=author,
        content=content,
        change_summary=summary,
    )
    for index, item in enumerate(assessments or [], start=1):
        Assessment.objects.create(
            version=version,
            title=item["title"],
            description=item.get("description", ""),
            percentage=item["percentage"],
            due_period=item.get("due_period", ""),
            position=index,
        )
    plan.current_version = version
    if plan.status == CoursePlan.Status.APPROVED:
        plan.status = CoursePlan.Status.DRAFT
        plan.approved_at = None
    plan.save(update_fields=["current_version", "status", "approved_at", "updated_at"])
    record_content_diff(plan, previous, version, author)
    return version


def record_content_diff(plan, old_version, new_version, actor):
    old_content = old_version.content if old_version else {}
    new_content = new_version.content
    for key in sorted(set(old_content) | set(new_content)):
        old_value = str(old_content.get(key, ""))
        new_value = str(new_content.get(key, ""))
        if old_value != new_value:
            AuditLog.objects.create(
                plan=plan,
                version=new_version,
                actor=actor,
                section=key,
                field_name=key,
                old_value=old_value,
                new_value=new_value,
                action="modification",
            )


@transaction.atomic
def submit_for_approval(plan, actor):
    if not plan.current_version:
        raise ValueError("Le plan doit avoir une version avant la soumission.")
    plan.status = CoursePlan.Status.PROGRAM_REVIEW
    plan.submitted_at = timezone.now()
    plan.save(update_fields=["status", "submitted_at", "updated_at"])
    ApprovalStep.objects.get_or_create(plan=plan, step=ApprovalStep.Step.PROGRAM, defaults={"position": 1})
    ApprovalStep.objects.get_or_create(plan=plan, step=ApprovalStep.Step.LEAD, defaults={"position": 2})
    ApprovalStep.objects.get_or_create(plan=plan, step=ApprovalStep.Step.DIRECTION, defaults={"position": 3})
    ApprovalAction.objects.create(
        plan=plan,
        version=plan.current_version,
        actor=actor,
        action=ApprovalAction.Action.SUBMIT,
        step="program",
    )


def current_approval_step(plan):
    return plan.approval_steps.filter(approved_at__isnull=True, rejected_at__isnull=True).order_by("position").first()


@transaction.atomic
def approve_step(plan, actor, comment=""):
    step = current_approval_step(plan)
    if not step:
        return sign_final(plan, actor, comment)
    step.approved_at = timezone.now()
    step.comment = comment
    step.save(update_fields=["approved_at", "comment", "updated_at"])
    ApprovalAction.objects.create(
        plan=plan,
        version=plan.current_version,
        actor=actor,
        action=ApprovalAction.Action.APPROVE,
        step=step.step,
        comment=comment,
    )
    next_step = current_approval_step(plan)
    if next_step and next_step.step == ApprovalStep.Step.LEAD:
        plan.status = CoursePlan.Status.LEAD_REVIEW
    elif next_step and next_step.step == ApprovalStep.Step.DIRECTION:
        plan.status = CoursePlan.Status.DIRECTION_REVIEW
    else:
        sign_final(plan, actor, comment)
        return
    plan.save(update_fields=["status", "updated_at"])


@transaction.atomic
def reject_plan(plan, actor, comment=""):
    step = current_approval_step(plan)
    if step:
        step.rejected_at = timezone.now()
        step.comment = comment
        step.save(update_fields=["rejected_at", "comment", "updated_at"])
    plan.status = CoursePlan.Status.REJECTED
    plan.save(update_fields=["status", "updated_at"])
    ApprovalAction.objects.create(
        plan=plan,
        version=plan.current_version,
        actor=actor,
        action=ApprovalAction.Action.REJECT,
        step=step.step if step else "",
        comment=comment,
    )


def sign_final(plan, actor, comment=""):
    plan.status = CoursePlan.Status.APPROVED
    plan.approved_at = timezone.now()
    plan.current_version.is_locked = True
    plan.current_version.save(update_fields=["is_locked", "updated_at"])
    plan.save(update_fields=["status", "approved_at", "updated_at"])
    OfficialSignature.objects.get_or_create(
        plan=plan,
        version=plan.current_version,
        defaults={"signed_by": actor, "signature_label": actor.get_full_name() or actor.username},
    )
    ApprovalAction.objects.create(
        plan=plan,
        version=plan.current_version,
        actor=actor,
        action=ApprovalAction.Action.SIGN,
        step="final",
        comment=comment,
    )


def create_policy_clause_batch(user, queryset, clause):
    operation = BatchOperation.objects.create(
        created_by=user,
        operation_type=BatchOperation.OperationType.POLICY_CLAUSE,
        criteria={"count": queryset.count()},
        payload={"generative_ai_clause": clause},
    )
    preview = []
    for plan in queryset:
        old_clause = ""
        if plan.current_version:
            old_clause = plan.current_version.content.get("generative_ai_clause", "")
        preview.append({"plan_id": plan.pk, "code": plan.offering.course.code, "old": old_clause, "new": clause})
        BatchOperationItem.objects.create(operation=operation, plan=plan, before_version=plan.current_version)
    operation.preview = preview
    operation.save(update_fields=["preview", "updated_at"])
    return operation


@transaction.atomic
def apply_policy_clause_batch(operation):
    clause = operation.payload["generative_ai_clause"]
    for item in operation.items.select_related("plan__current_version"):
        plan = item.plan
        content = deepcopy(plan.current_version.content)
        content["generative_ai_clause"] = clause
        version = save_new_version(
            plan=plan,
            author=operation.created_by,
            content=content,
            summary=f"Batch #{operation.pk}: mise a jour clause IA",
        )
        item.after_version = version
        item.status = "applied"
        item.save(update_fields=["after_version", "status", "updated_at"])
    operation.applied_at = timezone.now()
    operation.save(update_fields=["applied_at", "updated_at"])


def build_plans_workbook(queryset):
    wb = Workbook()
    ws = wb.active
    ws.title = "Plans de cours"
    ws.append(["Programme", "Session", "Code cours", "Titre", "Langue", "Statut", "Responsable", "Maj"])
    for plan in queryset.select_related("offering__program", "offering__course", "owner"):
        ws.append(
            [
                plan.offering.program.code,
                plan.offering.session,
                plan.offering.course.code,
                plan.title,
                plan.language,
                plan.get_status_display(),
                plan.owner.get_full_name() or plan.owner.username,
                plan.updated_at.strftime("%Y-%m-%d"),
            ]
        )
    return wb


def import_courses_from_workbook(workbook):
    ws = workbook.active
    created = 0
    updated = 0
    errors = []
    for row_index, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
        code, title_fr, title_en, credits, theory, lab, personal = (list(row) + [None] * 7)[:7]
        if not code or not title_fr:
            errors.append(f"Ligne {row_index}: code et titre FR requis")
            continue
        obj, was_created = Course.objects.update_or_create(
            code=str(code).strip(),
            defaults={
                "title_fr": str(title_fr).strip(),
                "title_en": str(title_en or "").strip(),
                "credits": credits or 0,
                "total_hours": (theory or 0) * 15 + (lab or 0) * 15,
                "weighting": f"{theory or 0}-{lab or 0}-{personal or 0}",
                "theory_hours": theory or 0,
                "lab_hours": lab or 0,
                "personal_work_hours": personal or 0,
            },
        )
        created += 1 if was_created else 0
        updated += 0 if was_created else 1
    return {"created": created, "updated": updated, "errors": errors}


def render_plan_pdf(plan, html=None):
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    story = [
        Paragraph(f"{plan.offering.course.code} - {plan.title}", styles["Title"]),
        Paragraph(f"{plan.offering.program.name_fr} | Session {plan.offering.session} | {plan.language.upper()}", styles["Normal"]),
        Spacer(1, 14),
    ]
    if plan.current_version:
        for key, value in plan.current_version.content.items():
            story.append(Paragraph(str(key).replace("_", " ").title(), styles["Heading2"]))
            story.append(Paragraph(str(value).replace("\n", "<br/>"), styles["BodyText"]))
            story.append(Spacer(1, 8))
        rows = [["Evaluation", "Pourcentage"]]
        rows.extend([[assessment.title, f"{assessment.percentage} %"] for assessment in plan.current_version.assessments.all()])
        if len(rows) > 1:
            table = Table(rows, colWidths=[360, 100])
            table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8eef5")),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#aeb8c2")),
                        ("PADDING", (0, 0), (-1, -1), 6),
                    ]
                )
            )
            story.append(Paragraph("Evaluations", styles["Heading2"]))
            story.append(table)
    if hasattr(plan, "official_signature"):
        story.append(Spacer(1, 14))
        story.append(Paragraph(f"Signature officielle: {plan.official_signature.signature_label}", styles["Normal"]))
    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()
