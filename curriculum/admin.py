from django.contrib import admin

from .models import (
    ApprovalAction,
    ApprovalStep,
    Assessment,
    AuditLog,
    BatchOperation,
    BatchOperationItem,
    Course,
    CourseOffering,
    CoursePlan,
    CoursePlanVersion,
    CourseTemplate,
    OfficialSignature,
    Program,
    TemplateSection,
)


class TemplateSectionInline(admin.TabularInline):
    model = TemplateSection
    extra = 1


@admin.register(CourseTemplate)
class CourseTemplateAdmin(admin.ModelAdmin):
    list_display = ("name", "program_type", "language", "is_internship", "is_active")
    list_filter = ("program_type", "language", "is_internship", "is_active")
    search_fields = ("name",)
    inlines = [TemplateSectionInline]


@admin.register(Program)
class ProgramAdmin(admin.ModelAdmin):
    list_display = ("code", "name_fr", "program_type", "is_active")
    list_filter = ("program_type", "is_active")
    search_fields = ("code", "name_fr", "name_en")


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "title_fr",
        "total_hours",
        "weighting",
        "competency_code",
        "credits",
        "is_internship",
    )
    list_filter = ("is_internship",)
    search_fields = ("code", "title_fr", "title_en", "competency_code", "competency_statement")


@admin.register(CourseOffering)
class CourseOfferingAdmin(admin.ModelAdmin):
    list_display = ("program", "course", "session", "academic_year", "teacher")
    list_filter = ("program", "session", "academic_year")
    search_fields = ("program__code", "course__code", "course__title_fr", "teacher__username")
    autocomplete_fields = ("program", "course", "teacher")


class AssessmentInline(admin.TabularInline):
    model = Assessment
    extra = 0


@admin.register(CoursePlanVersion)
class CoursePlanVersionAdmin(admin.ModelAdmin):
    list_display = ("plan", "number", "author", "is_locked", "created_at")
    list_filter = ("is_locked", "created_at")
    search_fields = ("plan__title", "plan__offering__course__code", "author__username")
    readonly_fields = ("created_at", "updated_at")
    inlines = [AssessmentInline]


class CoursePlanVersionInline(admin.TabularInline):
    model = CoursePlanVersion
    extra = 0
    fields = ("number", "author", "change_summary", "is_locked", "created_at")
    readonly_fields = ("number", "author", "change_summary", "is_locked", "created_at")
    can_delete = False


class ApprovalStepInline(admin.TabularInline):
    model = ApprovalStep
    extra = 0


@admin.register(CoursePlan)
class CoursePlanAdmin(admin.ModelAdmin):
    list_display = ("title", "course_code", "program_code", "language", "status", "owner", "updated_at")
    list_filter = ("status", "language", "offering__program", "offering__session")
    search_fields = ("title", "offering__course__code", "offering__course__title_fr", "owner__username")
    autocomplete_fields = ("offering", "template", "owner", "current_version")
    readonly_fields = ("submitted_at", "approved_at", "created_at", "updated_at")
    inlines = [CoursePlanVersionInline, ApprovalStepInline]

    @admin.display(description="Cours")
    def course_code(self, obj):
        return obj.offering.course.code

    @admin.display(description="Programme")
    def program_code(self, obj):
        return obj.offering.program.code


@admin.register(ApprovalAction)
class ApprovalActionAdmin(admin.ModelAdmin):
    list_display = ("plan", "action", "step", "actor", "created_at")
    list_filter = ("action", "step", "created_at")
    search_fields = ("plan__title", "actor__username")
    readonly_fields = ("created_at", "updated_at")


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("plan", "action", "section", "actor", "created_at")
    list_filter = ("action", "section", "created_at")
    search_fields = ("plan__title", "section", "actor__username")
    readonly_fields = ("created_at", "updated_at")


class BatchOperationItemInline(admin.TabularInline):
    model = BatchOperationItem
    extra = 0
    readonly_fields = ("plan", "before_version", "after_version", "status")
    can_delete = False


@admin.register(BatchOperation)
class BatchOperationAdmin(admin.ModelAdmin):
    list_display = ("id", "operation_type", "created_by", "applied_at", "rolled_back_at", "created_at")
    list_filter = ("operation_type", "applied_at", "rolled_back_at")
    readonly_fields = ("criteria", "payload", "preview", "applied_at", "rolled_back_at", "created_at", "updated_at")
    inlines = [BatchOperationItemInline]


@admin.register(OfficialSignature)
class OfficialSignatureAdmin(admin.ModelAdmin):
    list_display = ("plan", "signed_by", "signed_at", "signature_label")
    search_fields = ("plan__title", "signed_by__username", "signature_label")
