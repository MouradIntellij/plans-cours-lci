from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand

from curriculum.models import Course, CourseOffering, CoursePlan, CourseTemplate, Program, TemplateSection
from curriculum.services import create_initial_version, save_new_version


class Command(BaseCommand):
    help = "Cree des donnees de demonstration pour le prototype."

    def handle(self, *args, **options):
        User = get_user_model()
        admin, _ = User.objects.get_or_create(username="admin", defaults={"email": "admin@example.com", "is_staff": True})
        admin.is_superuser = True
        admin.is_staff = True
        admin.set_password("Admin123!ChangeMe")
        admin.save()

        teacher, _ = User.objects.get_or_create(
            username="enseignant",
            defaults={"email": "enseignant@example.com", "first_name": "Marie France", "last_name": "Tasse"},
        )
        teacher.set_password("Demo123!ChangeMe")
        teacher.save()

        direction_group, _ = Group.objects.get_or_create(name="Direction adjointe")
        for codename in ["can_approve_program", "can_approve_lead", "can_approve_direction", "can_run_batch_update"]:
            permission = Permission.objects.get(codename=codename)
            direction_group.permissions.add(permission)
        admin.groups.add(direction_group)

        program, _ = Program.objects.get_or_create(
            code="420.AA",
            defaults={"name_fr": "Techniques de l'informatique", "name_en": "Computer Science", "program_type": Program.ProgramType.DEC},
        )
        course, _ = Course.objects.get_or_create(
            code="420-TT4-AS",
            defaults={
                "title_fr": "Tendances technologiques",
                "title_en": "Technology Trends",
                "total_hours": 60,
                "weighting": "2-2-2",
                "credits": 2.66,
                "theory_hours": 2,
                "lab_hours": 2,
                "personal_work_hours": 2,
                "competency_code": "00SH",
                "competency_statement": "S'adapter a des technologies informatiques",
                "competencies": "A l'aide de sources d'information. A l'aide d'applications et d'equipement informatique.",
            },
        )
        offering, _ = CourseOffering.objects.get_or_create(
            program=program,
            course=course,
            session=1,
            academic_year="2026-2027",
            defaults={"teacher": teacher},
        )
        template, _ = CourseTemplate.objects.get_or_create(
            name="Gabarit DEC FR - Cours regulier",
            program_type=Program.ProgramType.DEC,
            language=CourseTemplate.Language.FR,
            is_internship=False,
        )
        sections = [
            ("course_contribution", "Contribution du cours au programme"),
            ("course_situation", "Situation du cours"),
            ("course_scope", "Portee du cours"),
            ("competency_context", "Contexte de realisation de la competence"),
            ("general_performance_criteria", "Criteres generaux de performance"),
            ("competency_elements", "Elements de competence et criteres de performance"),
            ("main_topics", "Principaux themes traites"),
            ("learning_activities", "Activites d'apprentissage"),
            ("formative_evaluation", "Evaluation formative"),
            ("assessments_notes", "Evaluation des apprentissages"),
            ("student_commitment", "Engagement de l'eleve"),
            ("teacher_commitment", "Engagement de l'enseignant"),
            ("language_requirements", "Exigences linguistiques"),
            ("attendance_policy", "Presence au cours"),
            ("plagiarism_policy", "Plagiat et fraude"),
            ("late_work_policy", "Remise des travaux et epreuves"),
            ("classroom_rules", "Reglements et ligne de conduite"),
            ("mandatory_material", "Materiel obligatoire"),
            ("bibliography", "Bibliographie"),
            ("generative_ai_clause", "Clause IA generative"),
            ("direction_approval", "Approbation de la direction des etudes"),
        ]
        for position, (key, title) in enumerate(sections, start=1):
            TemplateSection.objects.get_or_create(template=template, key=key, defaults={"title": title, "position": position})

        plan, created = CoursePlan.objects.get_or_create(
            offering=offering,
            template=template,
            language=CoursePlan.Language.FR,
            title=course.title_fr,
            defaults={"owner": teacher},
        )
        if created or not plan.current_version:
            create_initial_version(plan, teacher)
            content = plan.current_version.content
            content.update(
                {
                    "course_situation": (
                        "Ce cours est situe a la quatrieme session du programme Programmeur analyste "
                        "et a la sixieme session du programme Techniques de l'informatique."
                    ),
                    "course_scope": (
                        "Les etudiants explorent les tendances de l'industrie, les frameworks front-end, "
                        "Node.js, la gestion des paquets, Docker et les pratiques de deploiement."
                    ),
                    "general_performance_criteria": (
                        "Curiosite intellectuelle, pensee critique, analyse, initiative et organisation."
                    ),
                    "competency_elements": (
                        "1. Effectuer une veille technologique. 2. Experimenter une technologie materielle "
                        "ou logicielle. 3. Formuler des avis sur la technologie."
                    ),
                    "main_topics": (
                        "Gestion des conteneurs, Docker Desktop, Docker Hub, Javascript ES6, React.js, "
                        "Node.js et gestion des packages NPM."
                    ),
                    "learning_activities": (
                        "Demonstrations, etudes de cas, projet, resolution de problemes pratiques, "
                        "travaux et discussions de groupe."
                    ),
                    "formative_evaluation": (
                        "Laboratoires de fin de chapitre, travaux de groupe, etudes de cas et retroaction "
                        "de l'enseignant."
                    ),
                    "assessments_notes": "Evaluation sommative: examen mi-session, projet et examen final.",
                    "student_commitment": (
                        "L'eleve s'engage a participer aux activites, effectuer le travail personnel et "
                        "remettre les travaux a temps."
                    ),
                    "teacher_commitment": (
                        "L'enseignant s'engage a planifier des activites variees, offrir une retroaction "
                        "frequente et evaluer avec equite."
                    ),
                    "language_requirements": "Des points peuvent etre retranches pour les erreurs linguistiques.",
                    "attendance_policy": "La presence et la participation aux cours sont obligatoires.",
                    "plagiarism_policy": "Tout plagiat ou fraude entraine la note 0 pour l'evaluation concernee.",
                    "late_work_policy": "Tout retard peut entrainer la note 0, sauf motif accepte.",
                    "classroom_rules": "Les retards, departs hatiques et comportements non conformes sont encadres.",
                    "mandatory_material": "Ordinateur portable conforme aux specifications du College LaSalle.",
                    "bibliography": "Documents du cours disponibles sur Omnivox.",
                }
            )
            save_new_version(
                plan,
                teacher,
                content,
                assessments=[
                    {"title": "Travaux pratiques", "percentage": 30},
                    {"title": "Examen pratique", "percentage": 30},
                    {"title": "Projet final", "percentage": 40},
                ],
                summary="Contenu demo complete",
            )

        self.stdout.write(self.style.SUCCESS("Donnees demo creees. Compte admin: admin / Admin123!ChangeMe"))
