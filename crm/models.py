
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone


class Client(models.Model):

    class ClientType(models.TextChoices):
        PERSON = 'person', 'Individual'
        COMPANY = 'company', 'Company'

    class Status(models.TextChoices):
        POTENTIAL = 'potential', 'Potential'
        CURRENT = 'current', 'Current'
        FORMER = 'former', 'Former'

    name = models.CharField(max_length=200)
    client_type = models.CharField(
        max_length=20,
        choices=ClientType.choices,
        default=ClientType.PERSON
    )

    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    address = models.TextField(blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.POTENTIAL
    )

    notes = models.TextField(blank=True)

    assigned_to = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='clients'
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class Interaction(models.Model):

    class InteractionType(models.TextChoices):
        CALL = 'call', 'Call'
        MEETING = 'meeting', 'Meeting'
        EMAIL = 'email', 'Email'
        ORDER = 'order', 'Order'
        OTHER = 'other', 'Other'

    client = models.ForeignKey(
        Client,
        on_delete=models.CASCADE,
        related_name='interactions'
    )

    interaction_type = models.CharField(
        max_length=20,
        choices=InteractionType.choices
    )

    date = models.DateTimeField(default=timezone.now)
    description = models.TextField()
    results = models.TextField(blank=True)
    next_steps = models.TextField(blank=True)

    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date']

    def __str__(self):
        return f"{self.get_interaction_type_display()} - {self.client.name}"


class Task(models.Model):

    class TaskStatus(models.TextChoices):
        PENDING = 'pending', 'Pending'
        COMPLETED = 'completed', 'Completed'

    client = models.ForeignKey(
        Client,
        on_delete=models.CASCADE,
        related_name='tasks'
    )

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    due_date = models.DateTimeField()

    status = models.CharField(
        max_length=20,
        choices=TaskStatus.choices,
        default=TaskStatus.PENDING
    )

    completed_at = models.DateTimeField(null=True, blank=True)

    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['due_date']

    def __str__(self):
        return f"{self.title} - {self.client.name}"
