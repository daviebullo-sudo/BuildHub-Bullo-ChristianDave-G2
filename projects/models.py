from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import F, Q
from django.urls import reverse

from accounts.models import contact_number_validator


class Project(models.Model):
    """A renovation project owned by a homeowner and optionally assigned to a contractor."""

    class Status(models.TextChoices):
        PLANNING = 'planning', 'Planning'
        IN_PROGRESS = 'in_progress', 'In Progress'
        ON_HOLD = 'on_hold', 'On Hold'
        COMPLETED = 'completed', 'Completed'

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='projects'
    )
    contractor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_projects',
        limit_choices_to={'role': 'contractor'},
    )
    title = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    location = models.CharField(max_length=200, blank=True)
    estimated_budget = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal('0'))]
    )
    start_date = models.DateField()
    target_completion_date = models.DateField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PLANNING)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.CheckConstraint(
                condition=Q(target_completion_date__gt=F('start_date')),
                name='project_target_after_start',
            ),
            models.CheckConstraint(
                condition=Q(estimated_budget__gte=0),
                name='project_budget_not_negative',
            ),
        ]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse('projects:detail', args=[self.pk])

    @property
    def remaining_budget(self):
        spent = getattr(self, 'spent', None) or Decimal('0')
        return self.estimated_budget - spent

    @property
    def progress(self):
        tasks = getattr(self, 'tasks', None)
        if tasks is not None:
            task_list = list(tasks.all())
            if task_list:
                completed = sum(task.status == ProjectTask.Status.DONE for task in task_list)
                in_progress = sum(task.status == ProjectTask.Status.IN_PROGRESS for task in task_list)
                return round((completed + (in_progress * 0.5)) * 100 / len(task_list))
        if self.status == self.Status.COMPLETED:
            return 100
        if self.status == self.Status.IN_PROGRESS:
            return 50
        if self.status == self.Status.ON_HOLD:
            return 25
        return 0


class Expense(models.Model):
    class Category(models.TextChoices):
        LABOR = 'labor', 'Labor'
        MATERIALS = 'materials', 'Materials'
        EQUIPMENT = 'equipment', 'Equipment'
        PERMITS = 'permits', 'Permits'
        UTILITIES = 'utilities', 'Utilities'
        OTHER = 'other', 'Other'

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='expenses')
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.MATERIALS)
    description = models.CharField(max_length=200)
    amount = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))]
    )
    date = models.DateField()
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='recorded_expenses'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date', '-created_at']
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gte=Decimal('0.01')),
                name='expense_amount_positive',
            ),
        ]

    def __str__(self):
        return f'{self.description} - PHP {self.amount}'


class Material(models.Model):
    class Status(models.TextChoices):
        PLANNED = 'planned', 'Planned'
        ORDERED = 'ordered', 'Ordered'
        PURCHASED = 'purchased', 'Purchased'

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='materials')
    name = models.CharField(max_length=200)
    quantity = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    unit = models.CharField(max_length=30, default='pcs')
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PLANNED)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='recorded_materials'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['status', 'name']
        constraints = [
            models.CheckConstraint(
                condition=Q(quantity__gte=Decimal('0.01')),
                name='material_quantity_positive',
            ),
        ]

    def __str__(self):
        return f'{self.name} ({self.quantity} {self.unit})'


class ProjectTask(models.Model):
    class Status(models.TextChoices):
        TO_DO = 'to_do', 'To Do'
        IN_PROGRESS = 'in_progress', 'In Progress'
        DONE = 'done', 'Done'

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='tasks')
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    due_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.TO_DO)
    worker = models.ForeignKey(
        'Worker',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_tasks',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='created_project_tasks'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['status', 'due_date', '-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=('worker', 'due_date'),
                condition=Q(worker__isnull=False, due_date__isnull=False),
                name='worker_task_due_date_unique',
            ),
        ]

    def __str__(self):
        return self.title


class Worker(models.Model):
    contractor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='workers',
        limit_choices_to={'role': 'contractor'},
    )
    name = models.CharField(max_length=200)
    role = models.CharField(max_length=100, blank=True)
    specialization = models.CharField(max_length=100, blank=True)
    trade = models.CharField(max_length=100, blank=True)
    contact_number = models.CharField(
        max_length=20, blank=True, validators=[contact_number_validator]
    )
    email = models.EmailField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name

    @property
    def display_name(self):
        return self.name
