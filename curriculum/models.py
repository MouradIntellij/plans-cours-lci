from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils import timezone


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Program(TimeStampedModel):
    class ProgramType(models.TextChoices):
        AEC = "AEC", "AEC"
        DEC = "DEC", "DEC"

    code = models.CharField(max_length=32, unique=True)
    name_fr = models.CharField(max_length=255)
    name_en = models.CharField(max_length=255, blank=True)
    program_type = models.CharField(max_length=8, choices=ProgramType.choices)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} - {self.name_fr}"


class Course(TimeStampedModel):
    code = models.CharField(max_length=32, unique=True)
    title_fr = models.CharField(max_length=255)
    title_en = models.CharField(max_length=255, blank=True)
    total_hours = models.PositiveSmallIntegerField(default=0)
    weighting = models.CharField(max_length=16, blank=True, help_text="Exemple: 2-2-2")
    credits = models.DecimalField(max_digits=4, decimal_places=2, default=0)
    theory_hours = models.PositiveSmallIntegerField(default=0)
    lab_hours = models.PositiveSmallIntegerField(default=0)
    personal_work_hours = models.PositiveSmallIntegerField(default=0)
    competency_code = models.CharField(max_length=32, blank=True)
    competency_statement = models.CharField(max_length=255, blank=True)
    competencies = models.TextField(blank=True)
    is_internship = models.BooleanField(default=False)

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} - {self.title_fr}"


class CourseOffering(TimeStampedModel):
    program = models.ForeignKey(Program, on_delete=models.PROTECT, related_name="offerings")
    course = models.ForeignKey(Course, on_delete=models.PROTECT, related_name="offerings")
    session = models.PositiveSmallIntegerField()
    academic_year = models.CharField(max_length=16, default="2026-2027")
    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="course_offerings",
    )

    class Meta:
        ordering = ["program__code", "session", "course__code"]
        unique_together = ("program", "course", "session", "academic_year")

    def __str__(self):
        return f"{self.program.code} | S{self.session} | {self.course.code}"


class CourseTemplate(TimeStampedModel):
    class Language(models.TextChoices):
        FR = "fr", "Francais"
        EN = "en", "English"

    name = models.CharField(max_length=255)
    program_type = models.CharField(max_length=8, choices=Program.ProgramType.choices)
    language = models.CharField(max_length=2, choices=Language.choices, default=Language.FR)
    is_internship = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["program_type", "language", "name"]

    def __str__(self):
        return f"{self.name} ({self.program_type}/{self.language})"


class TemplateSection(TimeStampedModel):
    template = models.ForeignKey(CourseTemplate, on_delete=models.CASCADE, related_name="sections")
    key = models.SlugField(max_length=80)
    title = models.CharField(max_length=255)
    instructions = models.TextField(blank=True)
    is_required = models.BooleanField(default=True)
    position = models.PositiveSmallIntegerField(default=1)

    class Meta:
        ordering = ["template", "position"]
        unique_together = ("template", "key")

    def __str__(self):
        return f"{self.template}: {self.title}"


class CoursePlan(TimeStampedModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Brouillon"
        SUBMITTED = "submitted", "Soumis"
        PROGRAM_REVIEW = "program_review", "Revision programme"
        LEAD_REVIEW = "lead_review", "Revision responsable"
        DIRECTION_REVIEW = "direction_review", "Revision direction"
        APPROVED = "approved", "Approuve"
        REJECTED = "rejected", "Refuse"
        ARCHIVED = "archived", "Archive"

    class Language(models.TextChoices):
        FR = "fr", "Francais"
        EN = "en", "English"

    offering = models.ForeignKey(CourseOffering, on_delete=models.PROTECT, related_name="plans")
    template = models.ForeignKey(CourseTemplate, on_delete=models.PROTECT, related_name="plans")
    language = models.CharField(max_length=2, choices=Language.choices, default=Language.FR)
    title = models.CharField(max_length=255)
    status = models.CharField(max_length=32, choices=Status.choices, default=Status.DRAFT)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="owned_plans")
    current_version = models.ForeignKey(
        "CoursePlanVersion",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    submitted_at = models.DateTimeField(null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-updated_at", "offering__course__code"]
        permissions = [
            ("can_approve_program", "Can approve at program level"),
            ("can_approve_lead", "Can approve as lead teacher"),
            ("can_approve_direction", "Can approve as direction"),
            ("can_run_batch_update", "Can run batch updates"),
        ]

    def __str__(self):
        return f"{self.offering.course.code} - {self.title}"

    def get_absolute_url(self):
        return reverse("plan_detail", kwargs={"pk": self.pk})


class CoursePlanVersion(TimeStampedModel):
    plan = models.ForeignKey(CoursePlan, on_delete=models.CASCADE, related_name="versions")
    number = models.PositiveIntegerField()
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="plan_versions")
    content = models.JSONField(default=dict)
    change_summary = models.TextField(blank=True)
    is_locked = models.BooleanField(default=False)

    class Meta:
        ordering = ["plan", "-number"]
        unique_together = ("plan", "number")

    def __str__(self):
        return f"{self.plan} v{self.number}"


class Assessment(TimeStampedModel):
    version = models.ForeignKey(CoursePlanVersion, on_delete=models.CASCADE, related_name="assessments")
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    percentage = models.DecimalField(max_digits=5, decimal_places=2)
    due_period = models.CharField(max_length=120, blank=True)
    position = models.PositiveSmallIntegerField(default=1)

    class Meta:
        ordering = ["version", "position"]

    def clean(self):
        if self.percentage <= 0:
            raise ValidationError("Le pourcentage doit etre positif.")

    def __str__(self):
        return f"{self.title} ({self.percentage}%)"


class ApprovalStep(TimeStampedModel):
    class Step(models.TextChoices):
        PROGRAM = "program", "Equipe programme"
        LEAD = "lead", "Professeur responsable"
        DIRECTION = "direction", "Direction adjointe"

    plan = models.ForeignKey(CoursePlan, on_delete=models.CASCADE, related_name="approval_steps")
    step = models.CharField(max_length=32, choices=Step.choices)
    position = models.PositiveSmallIntegerField()
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_approval_steps",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    rejected_at = models.DateTimeField(null=True, blank=True)
    comment = models.TextField(blank=True)

    class Meta:
        ordering = ["plan", "position"]
        unique_together = ("plan", "step")

    @property
    def is_done(self):
        return bool(self.approved_at)

    def __str__(self):
        return f"{self.plan} - {self.get_step_display()}"


class ApprovalAction(TimeStampedModel):
    class Action(models.TextChoices):
        SUBMIT = "submit", "Soumission"
        APPROVE = "approve", "Approbation"
        REJECT = "reject", "Refus"
        SIGN = "sign", "Signature finale"

    plan = models.ForeignKey(CoursePlan, on_delete=models.CASCADE, related_name="approval_actions")
    version = models.ForeignKey(CoursePlanVersion, on_delete=models.PROTECT, related_name="approval_actions")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="approval_actions")
    action = models.CharField(max_length=16, choices=Action.choices)
    step = models.CharField(max_length=32, blank=True)
    comment = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.plan} - {self.action}"


class OfficialSignature(TimeStampedModel):
    plan = models.OneToOneField(CoursePlan, on_delete=models.CASCADE, related_name="official_signature")
    version = models.OneToOneField(CoursePlanVersion, on_delete=models.PROTECT, related_name="official_signature")
    signed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="official_signatures")
    signed_at = models.DateTimeField(default=timezone.now)
    signature_label = models.CharField(max_length=255)

    def __str__(self):
        return f"Signature {self.plan} par {self.signed_by}"


class AuditLog(TimeStampedModel):
    plan = models.ForeignKey(CoursePlan, on_delete=models.CASCADE, related_name="audit_logs")
    version = models.ForeignKey(CoursePlanVersion, on_delete=models.SET_NULL, null=True, blank=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    section = models.CharField(max_length=120)
    field_name = models.CharField(max_length=120, blank=True)
    old_value = models.TextField(blank=True)
    new_value = models.TextField(blank=True)
    action = models.CharField(max_length=120)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.plan} - {self.action}"


class BatchOperation(TimeStampedModel):
    class OperationType(models.TextChoices):
        POLICY_CLAUSE = "policy_clause", "Mise a jour de clause"

    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="batch_operations")
    operation_type = models.CharField(max_length=32, choices=OperationType.choices)
    criteria = models.JSONField(default=dict)
    payload = models.JSONField(default=dict)
    preview = models.JSONField(default=list, blank=True)
    applied_at = models.DateTimeField(null=True, blank=True)
    rolled_back_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Batch #{self.pk} - {self.operation_type}"


class BatchOperationItem(TimeStampedModel):
    operation = models.ForeignKey(BatchOperation, on_delete=models.CASCADE, related_name="items")
    plan = models.ForeignKey(CoursePlan, on_delete=models.PROTECT, related_name="batch_items")
    before_version = models.ForeignKey(
        CoursePlanVersion,
        on_delete=models.PROTECT,
        related_name="batch_items_before",
        null=True,
        blank=True,
    )
    after_version = models.ForeignKey(
        CoursePlanVersion,
        on_delete=models.PROTECT,
        related_name="batch_items_after",
        null=True,
        blank=True,
    )
    status = models.CharField(max_length=32, default="preview")

    class Meta:
        ordering = ["operation", "plan"]
