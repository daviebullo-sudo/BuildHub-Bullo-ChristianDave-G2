from datetime import date
from decimal import Decimal

from django.core.management.base import BaseCommand

from accounts.models import User
from projects.models import Expense, Material, Project, ProjectTask, Worker


class Command(BaseCommand):
    help = 'Create demo homeowner and contractor accounts with a sample project.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--password',
            default='BuildHubTest#2026',
            help='Password assigned to both demo accounts.',
        )

    def handle(self, *args, **options):
        password = options['password']

        homeowner, _ = User.objects.update_or_create(
            username='demo_homeowner',
            defaults={
                'email': 'demo.homeowner@buildhub.local',
                'role': User.Role.HOMEOWNER,
                'first_name': 'Demo',
                'last_name': 'Homeowner',
            },
        )
        homeowner.set_password(password)
        homeowner.save()

        contractor, _ = User.objects.update_or_create(
            username='demo_contractor',
            defaults={
                'email': 'demo.contractor@buildhub.local',
                'role': User.Role.CONTRACTOR,
                'first_name': 'Demo',
                'last_name': 'Contractor',
            },
        )
        contractor.set_password(password)
        contractor.save()

        project, _ = Project.objects.update_or_create(
            owner=homeowner,
            title='Riverdale Kitchen Renovation',
            defaults={
                'contractor': contractor,
                'description': 'A demonstration kitchen renovation used for deployment evaluation.',
                'location': 'Manila, Philippines',
                'estimated_budget': Decimal('250000.00'),
                'start_date': date(2026, 12, 1),
                'target_completion_date': date(2027, 1, 31),
                'status': Project.Status.IN_PROGRESS,
            },
        )

        Expense.objects.update_or_create(
            project=project,
            description='Kitchen tiles',
            defaults={
                'category': Expense.Category.MATERIALS,
                'amount': Decimal('42000.00'),
                'date': date(2026, 12, 2),
                'created_by': homeowner,
            },
        )
        Material.objects.update_or_create(
            project=project,
            name='Ceramic tiles',
            defaults={
                'quantity': Decimal('60.00'),
                'unit': 'boxes',
                'status': Material.Status.ORDERED,
                'created_by': homeowner,
            },
        )
        worker, _ = Worker.objects.update_or_create(
            contractor=contractor,
            name='Marco Reyes',
            defaults={
                'role': 'Foreman',
                'specialization': 'Tile and carpentry',
                'trade': 'General construction',
                'contact_number': '+63 917 555 0101',
                'email': 'marco.reyes@buildhub.local',
                'is_active': True,
            },
        )
        ProjectTask.objects.update_or_create(
            project=project,
            title='Install kitchen cabinets',
            defaults={
                'description': 'Install and align the upper and lower kitchen cabinets.',
                'due_date': date(2026, 12, 15),
                'status': ProjectTask.Status.IN_PROGRESS,
                'worker': worker,
                'created_by': contractor,
            },
        )

        self.stdout.write(self.style.SUCCESS(
            'Created demo_homeowner and demo_contractor with sample project data.'
        ))
