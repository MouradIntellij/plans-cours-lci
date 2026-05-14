from io import BytesIO

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.db.models import Count
from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.utils import timezone
from openpyxl import load_workbook

from .forms import ApprovalForm, BatchPolicyClauseForm, CourseImportForm, CoursePlanContentForm, CoursePlanForm
from .models import CoursePlan
from .services import (
    apply_policy_clause_batch,
    approve_step,
    build_plans_workbook,
    create_initial_version,
    create_policy_clause_batch,
    import_courses_from_workbook,
    reject_plan,
    render_plan_pdf,
    save_new_version,
    submit_for_approval,
)


def filtered_plans(request):
    queryset = CoursePlan.objects.select_related("offering__program", "offering__course", "owner", "current_version")
    program = request.GET.get("program")
    status = request.GET.get("status")
    language = request.GET.get("language")
    q = request.GET.get("q")
    if program:
        queryset = queryset.filter(offering__program__code__icontains=program)
    if status:
        queryset = queryset.filter(status=status)
    if language:
        queryset = queryset.filter(language=language)
    if q:
        queryset = queryset.filter(title__icontains=q) | queryset.filter(offering__course__code__icontains=q)
    return queryset


@login_required
def dashboard(request):
    counts = CoursePlan.objects.values("status").annotate(total=Count("id")).order_by("status")
    waiting = CoursePlan.objects.exclude(status__in=[CoursePlan.Status.APPROVED, CoursePlan.Status.ARCHIVED]).order_by(
        "-updated_at"
    )[:8]
    stale_date = timezone.now() - timezone.timedelta(days=180)
    stale_count = CoursePlan.objects.filter(updated_at__lt=stale_date).count()
    return render(request, "curriculum/dashboard.html", {"counts": counts, "waiting": waiting, "stale_count": stale_count})


@login_required
def plan_list(request):
    plans = filtered_plans(request).order_by("-updated_at")
    return render(request, "curriculum/plan_list.html", {"plans": plans, "statuses": CoursePlan.Status.choices})


@login_required
def plan_create(request):
    if request.method == "POST":
        form = CoursePlanForm(request.POST)
        if form.is_valid():
            plan = form.save()
            create_initial_version(plan, request.user)
            messages.success(request, "Plan de cours cree.")
            return redirect(plan)
    else:
        form = CoursePlanForm(initial={"owner": request.user})
    return render(request, "curriculum/plan_form.html", {"form": form, "title": "Nouveau plan de cours"})


@login_required
def plan_detail(request, pk):
    plan = get_object_or_404(
        CoursePlan.objects.select_related("offering__program", "offering__course", "owner", "current_version"),
        pk=pk,
    )
    return render(request, "curriculum/plan_detail.html", {"plan": plan, "approval_form": ApprovalForm()})


@login_required
def plan_edit(request, pk):
    plan = get_object_or_404(CoursePlan.objects.select_related("current_version"), pk=pk)
    if plan.current_version and plan.current_version.is_locked and not request.user.is_superuser:
        messages.error(request, "Cette version est verrouillee. Creez une nouvelle version via un administrateur.")
        return redirect(plan)
    initial = plan.current_version.content if plan.current_version else {}
    if plan.current_version:
        assessments = list(plan.current_version.assessments.all()[:3])
        for index, assessment in enumerate(assessments, start=1):
            initial[f"assessment_{index}_title"] = assessment.title
            initial[f"assessment_{index}_percentage"] = assessment.percentage
    if request.method == "POST":
        form = CoursePlanContentForm(request.POST)
        if form.is_valid():
            save_new_version(
                plan,
                request.user,
                form.content(),
                assessments=form.assessments(),
                summary=form.cleaned_data.get("change_summary") or "Mise a jour du contenu",
            )
            messages.success(request, "Nouvelle version enregistree.")
            return redirect(plan)
    else:
        form = CoursePlanContentForm(initial=initial)
    return render(request, "curriculum/content_form.html", {"form": form, "plan": plan})


@login_required
def plan_submit(request, pk):
    plan = get_object_or_404(CoursePlan, pk=pk)
    submit_for_approval(plan, request.user)
    messages.success(request, "Plan soumis au workflow d'approbation.")
    return redirect(plan)


@login_required
def plan_approve(request, pk):
    plan = get_object_or_404(CoursePlan, pk=pk)
    form = ApprovalForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        approve_step(plan, request.user, form.cleaned_data["comment"])
        messages.success(request, "Approbation enregistree.")
    return redirect(plan)


@login_required
def plan_reject(request, pk):
    plan = get_object_or_404(CoursePlan, pk=pk)
    form = ApprovalForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        reject_plan(plan, request.user, form.cleaned_data["comment"])
        messages.warning(request, "Plan refuse et retourne en correction.")
    return redirect(plan)


@login_required
def export_plans_excel(request):
    workbook = build_plans_workbook(filtered_plans(request))
    output = BytesIO()
    workbook.save(output)
    output.seek(0)
    response = HttpResponse(
        output.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = 'attachment; filename="plans_de_cours.xlsx"'
    return response


@login_required
def plan_pdf(request, pk):
    plan = get_object_or_404(
        CoursePlan.objects.select_related("offering__program", "offering__course", "owner", "current_version"),
        pk=pk,
    )
    html = render_to_string("curriculum/plan_pdf.html", {"plan": plan})
    pdf = render_plan_pdf(plan, html)
    return FileResponse(BytesIO(pdf), as_attachment=True, filename=f"plan_{plan.offering.course.code}.pdf")


@permission_required("curriculum.can_run_batch_update", raise_exception=True)
def batch_policy_clause(request):
    operation = None
    plans = CoursePlan.objects.select_related("offering__program", "offering__course", "current_version")
    if request.method == "POST":
        form = BatchPolicyClauseForm(request.POST)
        if form.is_valid():
            queryset = plans
            if form.cleaned_data["program"]:
                queryset = queryset.filter(offering__program__code__iexact=form.cleaned_data["program"])
            if form.cleaned_data["session"]:
                queryset = queryset.filter(offering__session=form.cleaned_data["session"])
            if form.cleaned_data["status"]:
                queryset = queryset.filter(status=form.cleaned_data["status"])
            operation = create_policy_clause_batch(request.user, queryset, form.cleaned_data["generative_ai_clause"])
            if form.cleaned_data["apply_now"]:
                apply_policy_clause_batch(operation)
                messages.success(request, f"Batch applique sur {operation.items.count()} plans.")
                return redirect("plan_list")
            messages.info(request, f"Previsualisation creee pour {operation.items.count()} plans.")
    else:
        form = BatchPolicyClauseForm()
    return render(request, "curriculum/batch_policy_clause.html", {"form": form, "operation": operation})


@permission_required("curriculum.add_course", raise_exception=True)
def import_courses(request):
    result = None
    if request.method == "POST":
        form = CourseImportForm(request.POST, request.FILES)
        if form.is_valid():
            workbook = load_workbook(form.cleaned_data["file"])
            result = import_courses_from_workbook(workbook)
            if result["errors"]:
                messages.warning(request, "Import termine avec erreurs.")
            else:
                messages.success(request, "Import Excel termine.")
    else:
        form = CourseImportForm()
    return render(request, "curriculum/import_courses.html", {"form": form, "result": result})
