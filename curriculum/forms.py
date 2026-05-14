from decimal import Decimal

from django import forms
from openpyxl import load_workbook

from .models import CoursePlan, CourseTemplate


class CoursePlanForm(forms.ModelForm):
    class Meta:
        model = CoursePlan
        fields = ["offering", "template", "language", "title", "owner"]

    def clean(self):
        cleaned = super().clean()
        offering = cleaned.get("offering")
        template = cleaned.get("template")
        language = cleaned.get("language")
        if offering and template:
            if template.program_type != offering.program.program_type:
                raise forms.ValidationError("Le gabarit ne correspond pas au type de programme.")
            if template.is_internship != offering.course.is_internship:
                raise forms.ValidationError("Le gabarit stage/cours regulier ne correspond pas au cours.")
            if template.language != language:
                raise forms.ValidationError("La langue du gabarit doit correspondre a la langue du plan.")
        return cleaned


class CoursePlanContentForm(forms.Form):
    course_contribution = forms.CharField(label="Contribution du cours au programme", widget=forms.Textarea, required=False)
    course_situation = forms.CharField(label="Situation du cours", widget=forms.Textarea, required=True)
    course_scope = forms.CharField(label="Portee du cours", widget=forms.Textarea, required=True)
    competency_context = forms.CharField(label="Contexte de realisation de la competence", widget=forms.Textarea, required=True)
    general_performance_criteria = forms.CharField(
        label="Criteres generaux de performance", widget=forms.Textarea, required=True
    )
    competency_elements = forms.CharField(
        label="Elements de competence et criteres de performance", widget=forms.Textarea, required=True
    )
    main_topics = forms.CharField(label="Principaux themes traites", widget=forms.Textarea, required=True)
    learning_activities = forms.CharField(label="Activites d'apprentissage", widget=forms.Textarea, required=True)
    formative_evaluation = forms.CharField(label="Evaluation formative", widget=forms.Textarea, required=True)
    assessments_notes = forms.CharField(label="Notes sur les evaluations", widget=forms.Textarea, required=False)
    student_commitment = forms.CharField(label="Engagement de l'eleve", widget=forms.Textarea, required=False)
    teacher_commitment = forms.CharField(label="Engagement de l'enseignant", widget=forms.Textarea, required=False)
    language_requirements = forms.CharField(label="Exigences linguistiques", widget=forms.Textarea, required=False)
    attendance_policy = forms.CharField(label="Presence au cours", widget=forms.Textarea, required=False)
    plagiarism_policy = forms.CharField(label="Plagiat et fraude", widget=forms.Textarea, required=False)
    late_work_policy = forms.CharField(label="Remise des travaux et epreuves", widget=forms.Textarea, required=False)
    classroom_rules = forms.CharField(label="Reglements et ligne de conduite", widget=forms.Textarea, required=False)
    mandatory_material = forms.CharField(label="Materiel obligatoire", widget=forms.Textarea, required=False)
    bibliography = forms.CharField(label="Bibliographie", widget=forms.Textarea, required=False)
    generative_ai_clause = forms.CharField(label="Clause IA generative", widget=forms.Textarea, required=True)
    direction_approval = forms.CharField(label="Approbation de la direction des etudes", widget=forms.Textarea, required=False)
    assessment_1_title = forms.CharField(label="Evaluation 1", required=True)
    assessment_1_percentage = forms.DecimalField(label="Pourcentage 1", min_value=Decimal("0.01"), max_value=Decimal("100"))
    assessment_2_title = forms.CharField(label="Evaluation 2", required=False)
    assessment_2_percentage = forms.DecimalField(label="Pourcentage 2", required=False, min_value=Decimal("0.01"), max_value=Decimal("100"))
    assessment_3_title = forms.CharField(label="Evaluation 3", required=False)
    assessment_3_percentage = forms.DecimalField(label="Pourcentage 3", required=False, min_value=Decimal("0.01"), max_value=Decimal("100"))
    change_summary = forms.CharField(label="Resume des changements", required=False, max_length=500)

    def clean(self):
        cleaned = super().clean()
        total = Decimal("0")
        for index in range(1, 4):
            title = cleaned.get(f"assessment_{index}_title")
            percentage = cleaned.get(f"assessment_{index}_percentage")
            if title and percentage:
                total += percentage
            elif title and not percentage:
                self.add_error(f"assessment_{index}_percentage", "Pourcentage requis.")
            elif percentage and not title:
                self.add_error(f"assessment_{index}_title", "Titre requis.")
        if total != Decimal("100"):
            raise forms.ValidationError(f"Le total des evaluations doit etre 100 %. Total actuel: {total} %.")
        return cleaned

    def content(self):
        return {
            key: self.cleaned_data[key]
            for key in [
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
        }

    def assessments(self):
        items = []
        for index in range(1, 4):
            title = self.cleaned_data.get(f"assessment_{index}_title")
            percentage = self.cleaned_data.get(f"assessment_{index}_percentage")
            if title and percentage:
                items.append({"title": title, "percentage": percentage})
        return items


class ApprovalForm(forms.Form):
    comment = forms.CharField(label="Commentaire", widget=forms.Textarea, required=False)


class BatchPolicyClauseForm(forms.Form):
    program = forms.CharField(label="Code programme", required=False)
    session = forms.IntegerField(label="Session", required=False, min_value=1)
    status = forms.ChoiceField(label="Statut", required=False, choices=[("", "Tous")] + list(CoursePlan.Status.choices))
    generative_ai_clause = forms.CharField(label="Nouvelle clause IA generative", widget=forms.Textarea, required=True)
    apply_now = forms.BooleanField(label="Appliquer maintenant", required=False)


class CourseImportForm(forms.Form):
    file = forms.FileField(label="Fichier Excel .xlsx")

    def clean_file(self):
        uploaded = self.cleaned_data["file"]
        if not uploaded.name.lower().endswith(".xlsx"):
            raise forms.ValidationError("Le fichier doit etre au format .xlsx.")
        try:
            uploaded.seek(0)
            load_workbook(uploaded)
            uploaded.seek(0)
        except Exception as exc:
            raise forms.ValidationError(f"Fichier Excel invalide: {exc}") from exc
        return uploaded
