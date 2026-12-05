from datetime import date
from decimal import Decimal

from django.contrib.auth.models import AnonymousUser
from django.db import IntegrityError, transaction
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.views.defaults import server_error

from accounts.models import User

from .models import Expense, Material, Project, ProjectTask, Worker

PASSWORD = 'StrongPass#2026'


def make_user(username, role=User.Role.HOMEOWNER):
    return User.objects.create_user(
        username=username,
        email=f'{username}@example.com',
        password=PASSWORD,
        role=role,
        first_name=username.title(),
        last_name='Tester',
    )


def make_project(owner, title='Kitchen Remodel', contractor=None, **kwargs):
    defaults = {
        'estimated_budget': '150000.00',
        'start_date': date(2026, 12, 1),
        'target_completion_date': date(2027, 2, 1),
    }
    defaults.update(kwargs)
    return Project.objects.create(owner=owner, title=title, contractor=contractor, **defaults)


def form_data(**overrides):
    data = {
        'title': 'Bathroom Renovation',
        'description': 'Replace tiles and fixtures.',
        'location': 'Cebu City',
        'estimated_budget': '85000.00',
        'start_date': '2026-12-01',
        'target_completion_date': '2027-01-15',
        'status': Project.Status.PLANNING.value,
        'contractor': '',
    }
    data.update(overrides)
    return data


class ProjectCreateTests(TestCase):
    url = reverse('projects:create')

    def setUp(self):
        self.owner = make_user('owner')
        self.client.login(username='owner', password=PASSWORD)

    def test_homeowner_can_create_project(self):
        response = self.client.post(self.url, form_data(), follow=True)
        project = Project.objects.get(title='Bathroom Renovation')
        self.assertEqual(project.owner, self.owner)
        self.assertRedirects(response, reverse('projects:detail', args=[project.pk]))
        self.assertContains(response, 'Project created successfully')

    def test_can_assign_a_contractor(self):
        builder = make_user('builder', User.Role.CONTRACTOR)
        self.client.post(self.url, form_data(contractor=builder.pk))
        self.assertEqual(Project.objects.get().contractor, builder)

    def test_contractor_choices_display_full_name(self):
        builder = make_user('jamie-contract', User.Role.CONTRACTOR)
        response = self.client.get(self.url)
        choices = dict(response.context['form'].fields['contractor'].choices)
        self.assertIn(builder.display_name, choices.values())
        self.assertNotIn(builder.username, choices.values())

    def test_cannot_assign_a_homeowner_as_contractor(self):
        other = make_user('other', User.Role.HOMEOWNER)
        response = self.client.post(self.url, form_data(contractor=other.pk))
        self.assertIn('contractor', response.context['form'].errors)
        self.assertEqual(Project.objects.count(), 0)

    def test_required_fields(self):
        response = self.client.post(self.url, {})
        errors = response.context['form'].errors
        for field in ('title', 'estimated_budget', 'start_date', 'target_completion_date'):
            self.assertIn(field, errors)
        self.assertEqual(Project.objects.count(), 0)

    def test_target_date_must_be_after_start_date(self):
        response = self.client.post(
            self.url, form_data(start_date='2026-12-10', target_completion_date='2026-12-01')
        )
        self.assertContains(response, 'must be later than the start date')
        self.assertEqual(Project.objects.count(), 0)

    def test_budget_cannot_be_negative(self):
        response = self.client.post(self.url, form_data(estimated_budget='-5'))
        self.assertIn('estimated_budget', response.context['form'].errors)
        self.assertEqual(Project.objects.count(), 0)

    def test_contractor_cannot_create_projects(self):
        make_user('builder', User.Role.CONTRACTOR)
        self.client.login(username='builder', password=PASSWORD)
        response = self.client.post(self.url, form_data())
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Project.objects.count(), 0)

    def test_anonymous_user_is_sent_to_login(self):
        self.client.logout()
        response = self.client.get(self.url)
        self.assertRedirects(
            response, f"{reverse('accounts:login')}?next={self.url}", fetch_redirect_response=False
        )


class ProjectReadTests(TestCase):
    def setUp(self):
        self.owner = make_user('owner')
        self.other_owner = make_user('other')
        self.builder = make_user('builder', User.Role.CONTRACTOR)
        self.stranger = make_user('stranger', User.Role.CONTRACTOR)
        self.mine = make_project(self.owner, 'My Kitchen', contractor=self.builder)
        self.theirs = make_project(self.other_owner, 'Their Garage')

    def test_homeowner_list_shows_only_own_projects(self):
        self.client.login(username='owner', password=PASSWORD)
        response = self.client.get(reverse('projects:list'))
        self.assertContains(response, 'My Kitchen')
        self.assertNotContains(response, 'Their Garage')

    def test_contractor_list_shows_only_assigned_projects(self):
        self.client.login(username='builder', password=PASSWORD)
        response = self.client.get(reverse('projects:list'))
        self.assertContains(response, 'My Kitchen')
        self.assertNotContains(response, 'Their Garage')

    def test_status_filter(self):
        make_project(self.owner, 'Done Deck', status=Project.Status.COMPLETED)
        self.client.login(username='owner', password=PASSWORD)
        response = self.client.get(reverse('projects:list'), {'status': 'completed'})
        self.assertContains(response, 'Done Deck')
        self.assertNotContains(response, 'My Kitchen')

    def test_project_search_matches_titles_without_exposing_other_users_projects(self):
        make_project(self.owner, 'Outdoor Kitchen')
        self.client.login(username='owner', password=PASSWORD)
        response = self.client.get(reverse('projects:list'), {'q': 'OUTDOOR'})
        self.assertContains(response, 'Outdoor Kitchen')
        self.assertNotContains(response, 'Their Garage')
        self.assertEqual(response.context['search_query'], 'OUTDOOR')

    def test_project_pagination_preserves_search_and_status_filters(self):
        for index in range(10):
            make_project(self.owner, f'Kitchen Extension {index}')
        self.client.login(username='owner', password=PASSWORD)
        url = reverse('projects:list')

        first_page = self.client.get(url, {'q': 'Kitchen', 'status': 'planning'})
        self.assertEqual(first_page.context['page_obj'].number, 1)
        self.assertEqual(len(first_page.context['projects']), 10)
        self.assertTrue(first_page.context['page_obj'].has_next())
        self.assertContains(first_page, 'q=Kitchen')
        self.assertContains(first_page, 'status=planning')
        self.assertContains(first_page, 'page=2')

        second_page = self.client.get(
            url, {'q': 'Kitchen', 'status': 'planning', 'page': '2'}
        )
        self.assertEqual(second_page.context['page_obj'].number, 2)
        self.assertEqual(len(second_page.context['projects']), 1)
        self.assertContains(second_page, 'My Kitchen')

    def test_owner_can_view_detail(self):
        self.client.login(username='owner', password=PASSWORD)
        response = self.client.get(reverse('projects:detail', args=[self.mine.pk]))
        self.assertContains(response, 'My Kitchen')
        self.assertContains(response, 'Edit')

    def test_assigned_contractor_can_view_but_not_edit_buttons(self):
        self.client.login(username='builder', password=PASSWORD)
        response = self.client.get(reverse('projects:detail', args=[self.mine.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, reverse('projects:update', args=[self.mine.pk]))

    def test_other_users_get_404(self):
        for username in ('other', 'stranger'):
            with self.subTest(user=username):
                self.client.login(username=username, password=PASSWORD)
                response = self.client.get(reverse('projects:detail', args=[self.mine.pk]))
                self.assertEqual(response.status_code, 404)

    @override_settings(DEBUG=False)
    def test_missing_project_uses_custom_404(self):
        self.client.login(username='owner', password=PASSWORD)
        response = self.client.get(reverse('projects:detail', args=[999999]))
        self.assertContains(response, 'Page not found', status_code=404)


class ProjectUpdateDeleteTests(TestCase):
    def setUp(self):
        self.owner = make_user('owner')
        self.other_owner = make_user('other')
        self.builder = make_user('builder', User.Role.CONTRACTOR)
        self.project = make_project(self.owner, 'My Kitchen', contractor=self.builder)

    def test_owner_can_update(self):
        self.client.login(username='owner', password=PASSWORD)
        url = reverse('projects:update', args=[self.project.pk])
        response = self.client.post(
            url, form_data(title='Updated Kitchen', status=Project.Status.IN_PROGRESS.value), follow=True
        )
        self.assertRedirects(response, reverse('projects:detail', args=[self.project.pk]))
        self.project.refresh_from_db()
        self.assertEqual(self.project.title, 'Updated Kitchen')
        self.assertEqual(self.project.status, Project.Status.IN_PROGRESS)

    def test_update_validates_dates(self):
        self.client.login(username='owner', password=PASSWORD)
        url = reverse('projects:update', args=[self.project.pk])
        response = self.client.post(
            url, form_data(start_date='2027-03-01', target_completion_date='2027-01-01')
        )
        self.assertContains(response, 'must be later than the start date')
        self.project.refresh_from_db()
        self.assertEqual(self.project.title, 'My Kitchen')

    def test_other_homeowner_cannot_update_or_delete(self):
        self.client.login(username='other', password=PASSWORD)
        update_url = reverse('projects:update', args=[self.project.pk])
        delete_url = reverse('projects:delete', args=[self.project.pk])
        self.assertEqual(self.client.post(update_url, form_data(title='Hacked')).status_code, 404)
        self.assertEqual(self.client.post(delete_url).status_code, 404)
        self.project.refresh_from_db()
        self.assertEqual(self.project.title, 'My Kitchen')

    def test_assigned_contractor_cannot_update_or_delete(self):
        self.client.login(username='builder', password=PASSWORD)
        self.client.post(reverse('projects:update', args=[self.project.pk]), form_data(title='Hacked'))
        self.client.post(reverse('projects:delete', args=[self.project.pk]))
        self.project.refresh_from_db()
        self.assertEqual(self.project.title, 'My Kitchen')

    def test_delete_asks_for_confirmation_first(self):
        self.client.login(username='owner', password=PASSWORD)
        response = self.client.get(reverse('projects:delete', args=[self.project.pk]))
        self.assertContains(response, 'Delete project?')
        self.assertTrue(Project.objects.filter(pk=self.project.pk).exists())

    def test_owner_can_delete(self):
        self.client.login(username='owner', password=PASSWORD)
        response = self.client.post(reverse('projects:delete', args=[self.project.pk]), follow=True)
        self.assertRedirects(response, reverse('projects:list'))
        self.assertContains(response, 'was deleted')
        self.assertFalse(Project.objects.filter(pk=self.project.pk).exists())


class BudgetTests(TestCase):
    def setUp(self):
        self.owner = make_user('budget-owner')
        self.builder = make_user('budget-builder', User.Role.CONTRACTOR)
        self.stranger = make_user('budget-stranger', User.Role.CONTRACTOR)
        self.project = make_project(
            self.owner,
            'Budget Kitchen',
            contractor=self.builder,
            estimated_budget='100000.00',
        )

    def test_owner_and_contractor_can_view_and_add_expenses(self):
        for user in (self.owner, self.builder):
            with self.subTest(user=user.username):
                self.client.login(username=user.username, password=PASSWORD)
                detail_url = reverse('projects:budget_detail', args=[self.project.pk])
                response = self.client.post(detail_url, {
                    'category': Expense.Category.MATERIALS,
                    'description': 'Tiles',
                    'amount': '12500.50',
                    'date': '2026-12-02',
                }, follow=True)
                self.assertRedirects(response, detail_url)
                self.assertContains(response, 'Expense recorded successfully')

        expense = Expense.objects.first()
        self.assertEqual(expense.created_by, self.builder)
        response = self.client.get(detail_url)
        self.assertEqual(response.context['spent'], Decimal('25001.00'))

    def test_budget_summary_shows_totals(self):
        Expense.objects.create(
            project=self.project,
            category=Expense.Category.LABOR,
            description='Installation',
            amount='25000.00',
            date=date(2026, 12, 2),
            created_by=self.builder,
        )
        self.client.login(username='budget-owner', password=PASSWORD)
        response = self.client.get(reverse('projects:budget_list'))
        self.assertContains(response, 'PHP 100,000.00')
        self.assertContains(response, 'PHP 25,000.00')
        self.assertContains(response, 'PHP 75,000.00')

    def test_unrelated_user_cannot_view_or_delete_expense(self):
        expense = Expense.objects.create(
            project=self.project,
            category=Expense.Category.OTHER,
            description='Delivery',
            amount='500.00',
            date=date(2026, 12, 2),
            created_by=self.owner,
        )
        self.client.login(username='budget-stranger', password=PASSWORD)
        detail_url = reverse('projects:budget_detail', args=[self.project.pk])
        self.assertEqual(self.client.get(detail_url).status_code, 404)
        self.assertEqual(
            self.client.post(reverse('projects:expense_delete', args=[expense.pk])).status_code,
            404,
        )


class ProgressTests(TestCase):
    def setUp(self):
        self.owner = make_user('progress-owner')
        self.builder = make_user('progress-builder', User.Role.CONTRACTOR)
        self.stranger = make_user('progress-stranger', User.Role.CONTRACTOR)
        self.project = make_project(
            self.owner,
            'Progress Kitchen',
            contractor=self.builder,
            status=Project.Status.IN_PROGRESS,
        )

    def test_owner_and_contractor_can_track_project_progress(self):
        for username in ('progress-owner', 'progress-builder'):
            with self.subTest(user=username):
                self.client.login(username=username, password=PASSWORD)
                url = reverse('projects:progress_detail', args=[self.project.pk])
                response = self.client.post(url, {
                    'title': f'{username} task',
                    'description': 'Complete this milestone.',
                    'due_date': '2026-12-15',
                    'status': ProjectTask.Status.TO_DO,
                }, follow=True)
                self.assertRedirects(response, url)
                self.assertContains(response, 'Progress task added successfully')

        self.assertEqual(ProjectTask.objects.filter(project=self.project).count(), 2)

    def test_worker_cannot_be_double_booked_on_the_same_date(self):
        worker = Worker.objects.create(contractor=self.builder, name='Taylor')
        ProjectTask.objects.create(
            project=self.project,
            title='First task',
            due_date=date(2026, 12, 15),
            worker=worker,
            created_by=self.owner,
        )
        self.client.login(username='progress-builder', password=PASSWORD)
        response = self.client.post(
            reverse('projects:progress_detail', args=[self.project.pk]),
            {
                'title': 'Second task',
                'due_date': '2026-12-15',
                'worker': worker.pk,
                'status': ProjectTask.Status.TO_DO,
            },
        )
        self.assertContains(response, 'already assigned to a task on that date')
        self.assertContains(response, 'Could not add the progress task')
        self.assertEqual(ProjectTask.objects.filter(worker=worker).count(), 1)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                ProjectTask.objects.create(
                    project=self.project,
                    title='Concurrent duplicate',
                    due_date=date(2026, 12, 15),
                    worker=worker,
                    created_by=self.owner,
                )

    def test_task_status_affects_percentage(self):
        task = ProjectTask.objects.create(
            project=self.project,
            title='Install cabinets',
            status=ProjectTask.Status.DONE,
            created_by=self.owner,
        )
        self.project.refresh_from_db()
        self.assertEqual(self.project.progress, 100)

        task.status = ProjectTask.Status.IN_PROGRESS
        task.save(update_fields=['status'])
        self.assertEqual(self.project.progress, 50)

    def test_progress_page_shows_task_totals_and_overdue_count(self):
        ProjectTask.objects.create(
            project=self.project,
            title='Past deadline',
            due_date=date(2026, 11, 1),
            status=ProjectTask.Status.TO_DO,
            created_by=self.owner,
        )
        ProjectTask.objects.create(
            project=self.project,
            title='Finished task',
            due_date=date(2026, 12, 15),
            status=ProjectTask.Status.DONE,
            created_by=self.owner,
        )
        self.client.login(username='progress-owner', password=PASSWORD)
        response = self.client.get(reverse('projects:progress_detail', args=[self.project.pk]))

        self.assertEqual(response.context['task_totals']['todo'], 1)
        self.assertEqual(response.context['task_totals']['done'], 1)
        self.assertEqual(response.context['task_totals']['overdue'], 1)
        self.assertContains(response, 'Tasks and milestones')
        self.assertContains(response, 'Overdue')

    def test_status_update_and_task_delete(self):
        task = ProjectTask.objects.create(
            project=self.project,
            title='Paint walls',
            status=ProjectTask.Status.TO_DO,
            created_by=self.owner,
        )
        self.client.login(username='progress-builder', password=PASSWORD)
        status_url = reverse('projects:project_status', args=[self.project.pk])
        self.assertEqual(
            self.client.post(status_url, {'status': Project.Status.COMPLETED}, follow=True).status_code,
            200,
        )
        self.project.refresh_from_db()
        self.assertEqual(self.project.status, Project.Status.COMPLETED)

        delete_url = reverse('projects:task_delete', args=[task.pk])
        response = self.client.post(delete_url, follow=True)
        self.assertContains(response, 'Progress task deleted.')
        self.assertFalse(ProjectTask.objects.filter(pk=task.pk).exists())

    def test_unrelated_user_cannot_view_progress(self):
        self.client.login(username='progress-stranger', password=PASSWORD)
        url = reverse('projects:progress_detail', args=[self.project.pk])
        self.assertEqual(self.client.get(url).status_code, 404)


class MaterialTests(TestCase):
    def setUp(self):
        self.owner = make_user('material-owner')
        self.builder = make_user('material-builder', User.Role.CONTRACTOR)
        self.stranger = make_user('material-stranger', User.Role.CONTRACTOR)
        self.project = make_project(self.owner, 'Material Kitchen', contractor=self.builder)
        self.other_project = make_project(self.stranger, 'Private Project')

    def test_materials_list_contains_only_visible_projects(self):
        self.client.login(username='material-builder', password=PASSWORD)
        response = self.client.get(reverse('projects:materials_list'))
        self.assertContains(response, 'Material Kitchen')
        self.assertNotContains(response, 'Private Project')

    def test_owner_and_assigned_contractor_can_add_and_update_material_status(self):
        for username in ('material-owner', 'material-builder'):
            with self.subTest(user=username):
                self.client.login(username=username, password=PASSWORD)
                detail_url = reverse('projects:materials_detail', args=[self.project.pk])
                response = self.client.post(detail_url, {
                    'name': 'Floor tiles',
                    'quantity': '12.50',
                    'unit': 'boxes',
                    'status': Material.Status.PLANNED,
                }, follow=True)
                self.assertRedirects(response, detail_url)
                self.assertContains(response, 'Material added successfully')

        materials = Material.objects.filter(project=self.project)
        self.assertEqual(materials.count(), 2)
        material = materials.first()
        self.client.login(username='material-builder', password=PASSWORD)
        response = self.client.post(
            reverse('projects:material_status', args=[material.pk]),
            {'status': Material.Status.PURCHASED},
            follow=True,
        )
        self.assertContains(response, 'Material status updated.')
        material.refresh_from_db()
        self.assertEqual(material.status, Material.Status.PURCHASED)

    def test_invalid_material_and_unauthorized_access_are_rejected(self):
        self.client.login(username='material-owner', password=PASSWORD)
        detail_url = reverse('projects:materials_detail', args=[self.project.pk])
        response = self.client.post(detail_url, {
            'name': 'Sand',
            'quantity': '0',
            'unit': 'bags',
            'status': Material.Status.PLANNED,
        })
        self.assertIn('quantity', response.context['form'].errors)
        self.assertFalse(Material.objects.exists())

        self.client.login(username='material-stranger', password=PASSWORD)
        self.assertEqual(self.client.get(detail_url).status_code, 404)

    def test_material_delete_requires_confirmation(self):
        material = Material.objects.create(
            project=self.project,
            name='Cement',
            quantity='5.00',
            unit='bags',
            created_by=self.owner,
        )
        self.client.login(username='material-owner', password=PASSWORD)
        delete_url = reverse('projects:material_delete', args=[material.pk])
        response = self.client.get(delete_url)
        self.assertContains(response, 'Delete material?')
        self.assertTrue(Material.objects.filter(pk=material.pk).exists())
        response = self.client.post(delete_url, follow=True)
        self.assertContains(response, 'Material deleted.')
        self.assertFalse(Material.objects.filter(pk=material.pk).exists())

    def test_negative_material_quantity_is_rejected_server_side(self):
        self.client.login(username='material-owner', password=PASSWORD)
        response = self.client.post(
            reverse('projects:materials_detail', args=[self.project.pk]),
            {
                'name': 'Sand',
                'quantity': '-1',
                'unit': 'bags',
                'status': Material.Status.PLANNED,
            },
        )
        self.assertIn('quantity', response.context['form'].errors)
        self.assertFalse(Material.objects.exists())


class WorkerValidationTests(TestCase):
    def setUp(self):
        self.builder = make_user('worker-builder', User.Role.CONTRACTOR)
        self.client.login(username='worker-builder', password=PASSWORD)

    def test_invalid_worker_contact_number_is_rejected_server_side(self):
        response = self.client.post(
            reverse('projects:worker_create'),
            {'name': 'Taylor', 'contact_number': '555-CALLME'},
        )
        self.assertIn('contact_number', response.context['form'].errors)
        self.assertContains(response, 'Could not add the worker')
        self.assertFalse(Worker.objects.exists())


class ErrorPageTests(TestCase):
    @override_settings(DEBUG=False)
    def test_invalid_url_uses_custom_404_without_debug_details(self):
        response = self.client.get('/not-a-real-page/')
        self.assertContains(response, 'Page not found', status_code=404)
        self.assertNotIn(b'Traceback', response.content)

    @override_settings(DEBUG=False)
    def test_server_error_handler_uses_custom_500(self):
        request = RequestFactory().get('/')
        request.user = AnonymousUser()
        response = server_error(request)
        self.assertEqual(response.status_code, 500)
        self.assertIn(b'Something went wrong', response.content)
        self.assertNotIn(b'Traceback', response.content)
