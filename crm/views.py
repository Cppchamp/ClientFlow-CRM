
from datetime import timedelta

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.db.models import Q, Count, Max
from django.utils import timezone
from django.utils.dateparse import parse_date

from .models import Client, Interaction, Task
from .forms import ClientForm, InteractionForm, TaskForm


# --------------------------------------------------
# EMPLOYEE ACCESS HELPERS
# --------------------------------------------------

def has_role(user, *role_names):
    return user.is_superuser or user.groups.filter(
        name__in=role_names
    ).exists()


def can_view_all_records(user):
    return has_role(user, "Administrator", "Manager")


def visible_clients(user):
    if can_view_all_records(user):
        return Client.objects.all()

    return Client.objects.filter(assigned_to=user)


def visible_interactions(user):
    if can_view_all_records(user):
        return Interaction.objects.all()

    return Interaction.objects.filter(client__assigned_to=user)


def visible_tasks(user):
    if can_view_all_records(user):
        return Task.objects.all()

    return Task.objects.filter(client__assigned_to=user)


# --------------------------------------------------
# DASHBOARD
# --------------------------------------------------

@login_required
@permission_required(
    ('crm.view_client', 'crm.view_interaction', 'crm.view_task'),
    raise_exception=True
)
def dashboard(request):
    now = timezone.now()

    clients = visible_clients(request.user)
    tasks = visible_tasks(request.user)
    interactions = visible_interactions(request.user)

    context = {
        'total_clients': clients.count(),

        'potential_clients': clients.filter(
            status='potential'
        ).count(),

        'current_clients': clients.filter(
            status='current'
        ).count(),

        'former_clients': clients.filter(
            status='former'
        ).count(),

        'upcoming_tasks': tasks.filter(
            status='pending',
            due_date__gte=now
        ).order_by('due_date')[:5],

        'overdue_tasks': tasks.filter(
            status='pending',
            due_date__lt=now
        ).count(),

        'recent_interactions': interactions.order_by(
            '-date'
        )[:5],

        'total_interactions': interactions.count(),
    }

    return render(request, 'crm/dashboard.html', context)


# --------------------------------------------------
# CLIENT LIST
# --------------------------------------------------

@login_required
@permission_required('crm.view_client', raise_exception=True)
def client_list(request):
    clients = visible_clients(request.user).select_related(
        'assigned_to'
    )

    search = request.GET.get('search', '').strip()
    status = request.GET.get('status', '')
    client_type = request.GET.get('client_type', '')

    if search:
        clients = clients.filter(
            Q(name__icontains=search) |
            Q(email__icontains=search) |
            Q(phone__icontains=search)
        )

    if status:
        clients = clients.filter(status=status)

    if client_type:
        clients = clients.filter(client_type=client_type)

    context = {
        'clients': clients,
        'search': search,
        'selected_status': status,
        'selected_type': client_type,
        'total_clients': visible_clients(request.user).count(),
    }

    return render(request, 'crm/clients.html', context)


# --------------------------------------------------
# ADD CLIENT
# --------------------------------------------------

@login_required
@permission_required('crm.add_client', raise_exception=True)
def client_create(request):
    if request.method == 'POST':
        form = ClientForm(request.POST)
    else:
        form = ClientForm()

    if not can_view_all_records(request.user):
        form.fields.pop('assigned_to', None)

    if request.method == 'POST':
        if form.is_valid():
            client = form.save(commit=False)

            if not can_view_all_records(request.user):
                client.assigned_to = request.user

            client.save()

            messages.success(
                request,
                'Client created successfully!'
            )

            return redirect('client_list')

    return render(request, 'crm/client_form.html', {
        'form': form,
        'page_title': 'Add New Client',
    })


# --------------------------------------------------
# EDIT CLIENT
# --------------------------------------------------

@login_required
@permission_required('crm.change_client', raise_exception=True)
def client_edit(request, pk):
    client = get_object_or_404(
        visible_clients(request.user),
        pk=pk
    )

    if request.method == 'POST':
        form = ClientForm(request.POST, instance=client)
    else:
        form = ClientForm(instance=client)

    if not can_view_all_records(request.user):
        form.fields.pop('assigned_to', None)

    if request.method == 'POST':
        if form.is_valid():
            form.save()

            messages.success(
                request,
                'Client updated successfully!'
            )

            return redirect('client_list')

    return render(request, 'crm/client_form.html', {
        'form': form,
        'page_title': 'Edit Client',
        'client': client,
    })


# --------------------------------------------------
# DELETE CLIENT
# --------------------------------------------------

@login_required
@permission_required('crm.delete_client', raise_exception=True)
def client_delete(request, pk):
    client = get_object_or_404(
        visible_clients(request.user),
        pk=pk
    )

    if request.method == 'POST':
        client.delete()

        messages.success(
            request,
            'Client deleted successfully!'
        )

        return redirect('client_list')

    return render(request, 'crm/client_confirm_delete.html', {
        'client': client,
    })


# --------------------------------------------------
# CLIENT DETAILS
# --------------------------------------------------

@login_required
@permission_required('crm.view_client', raise_exception=True)
def client_detail(request, pk):
    client = get_object_or_404(
        visible_clients(request.user).select_related('assigned_to'),
        pk=pk
    )

    interactions = client.interactions.select_related(
        'created_by'
    ).order_by('-date')

    tasks = client.tasks.order_by('due_date')

    context = {
        'client': client,
        'interactions': interactions,
        'tasks': tasks,
    }

    return render(request, 'crm/client_detail.html', context)


# --------------------------------------------------
# ADD INTERACTION
# --------------------------------------------------

@login_required
@permission_required('crm.add_interaction', raise_exception=True)
def interaction_create(request):
    if request.method == 'POST':
        form = InteractionForm(request.POST)
    else:
        initial = {}
        client_id = request.GET.get('client')

        if client_id:
            initial['client'] = client_id

        form = InteractionForm(initial=initial)

    form.fields['client'].queryset = visible_clients(request.user)

    if request.method == 'POST':
        if form.is_valid():
            interaction = form.save(commit=False)
            interaction.created_by = request.user
            interaction.save()

            messages.success(
                request,
                'Interaction recorded successfully!'
            )

            return redirect(
                'client_detail',
                pk=interaction.client.pk
            )

    return render(
        request,
        'crm/interaction_form.html',
        {
            'form': form,
            'page_title': 'Record New Interaction'
        }
    )


# --------------------------------------------------
# EDIT INTERACTION
# --------------------------------------------------

@login_required
@permission_required('crm.change_interaction', raise_exception=True)
def interaction_edit(request, pk):
    interaction = get_object_or_404(
        visible_interactions(request.user),
        pk=pk
    )

    if request.method == 'POST':
        form = InteractionForm(
            request.POST,
            instance=interaction
        )
    else:
        form = InteractionForm(instance=interaction)

    form.fields['client'].queryset = visible_clients(request.user)

    if request.method == 'POST':
        if form.is_valid():
            form.save()

            messages.success(
                request,
                'Interaction updated successfully!'
            )

            return redirect('interaction_list')

    return render(
        request,
        'crm/interaction_form.html',
        {
            'form': form,
            'page_title': 'Edit Interaction',
            'interaction': interaction,
        }
    )


# --------------------------------------------------
# DELETE INTERACTION
# --------------------------------------------------

@login_required
@permission_required('crm.delete_interaction', raise_exception=True)
def interaction_delete(request, pk):
    interaction = get_object_or_404(
        visible_interactions(request.user),
        pk=pk
    )

    if request.method == 'POST':
        interaction.delete()

        messages.success(
            request,
            'Interaction deleted successfully!'
        )

        return redirect('interaction_list')

    return render(
        request,
        'crm/interaction_confirm_delete.html',
        {
            'interaction': interaction,
        }
    )


# --------------------------------------------------
# INTERACTION LIST
# --------------------------------------------------

@login_required
@permission_required('crm.view_interaction', raise_exception=True)
def interaction_list(request):
    interactions = visible_interactions(request.user).select_related(
        'client',
        'created_by'
    ).order_by('-date')

    search = request.GET.get('search', '').strip()
    interaction_type = request.GET.get('type', '')

    if search:
        interactions = interactions.filter(
            Q(client__name__icontains=search) |
            Q(description__icontains=search) |
            Q(results__icontains=search)
        )

    if interaction_type:
        interactions = interactions.filter(
            interaction_type=interaction_type
        )

    context = {
        'interactions': interactions,
        'search': search,
        'selected_type': interaction_type,
    }

    return render(
        request,
        'crm/interactions.html',
        context
    )


# --------------------------------------------------
# TASK LIST
# --------------------------------------------------

@login_required
@permission_required('crm.view_task', raise_exception=True)
def task_list(request):
    tasks = visible_tasks(request.user).order_by('due_date')

    context = {
        'tasks': tasks,

        'pending_count': tasks.filter(
            status='pending'
        ).count(),

        'completed_count': tasks.filter(
            status='completed'
        ).count(),

        'overdue_count': tasks.filter(
            status='pending',
            due_date__lt=timezone.now()
        ).count(),
    }

    return render(request, 'crm/tasks.html', context)


# --------------------------------------------------
# CREATE TASK
# --------------------------------------------------

@login_required
@permission_required('crm.add_task', raise_exception=True)
def task_create(request):
    if request.method == 'POST':
        form = TaskForm(request.POST)
    else:
        initial = {}
        client_id = request.GET.get('client')

        if client_id:
            initial['client'] = client_id

        form = TaskForm(initial=initial)

    form.fields['client'].queryset = visible_clients(request.user)

    if request.method == 'POST':
        if form.is_valid():
            task = form.save(commit=False)
            task.created_by = request.user
            task.save()

            messages.success(
                request,
                'Task created successfully!'
            )

            return redirect(
                'client_detail',
                pk=task.client.pk
            )

    return render(
        request,
        'crm/task_form.html',
        {
            'form': form,
            'page_title': 'Create New Task'
        }
    )


# --------------------------------------------------
# COMPLETE TASK
# --------------------------------------------------

@login_required
@permission_required('crm.change_task', raise_exception=True)
def task_complete(request, pk):
    if request.method == 'POST':
        task = get_object_or_404(
            visible_tasks(request.user),
            pk=pk
        )

        task.status = 'completed'
        task.completed_at = timezone.now()
        task.save()

        messages.success(
            request,
            'Task marked as completed!'
        )

    return redirect('task_list')


# --------------------------------------------------
# POSTPONE TASK
# --------------------------------------------------

@login_required
@permission_required('crm.change_task', raise_exception=True)
def task_postpone(request, pk):
    if request.method == 'POST':
        task = get_object_or_404(
            visible_tasks(request.user),
            pk=pk
        )

        if task.status == 'pending':
            task.due_date = max(
                task.due_date,
                timezone.now()
            ) + timedelta(days=1)

            task.save(update_fields=['due_date'])

            messages.success(
                request,
                'Task postponed by one day!'
            )

    return redirect('task_list')


# --------------------------------------------------
# REPORTS
# --------------------------------------------------

@login_required
@permission_required(
    ('crm.view_client', 'crm.view_interaction'),
    raise_exception=True
)
def reports(request):
    today = timezone.localdate()
    cutoff = today - timedelta(days=30)

    start_value = request.GET.get('start_date', '')
    end_value = request.GET.get('end_date', '')

    start_date = parse_date(start_value) if start_value else None
    end_date = parse_date(end_value) if end_value else None

    interactions = visible_interactions(request.user).order_by('-date')

    if start_date:
        interactions = interactions.filter(
            date__date__gte=start_date
        )

    if end_date:
        interactions = interactions.filter(
            date__date__lte=end_date
        )

    interaction_summary = interactions.values(
        'interaction_type'
    ).annotate(
        total=Count('id')
    ).order_by('interaction_type')

    inactive_clients = visible_clients(request.user).annotate(
        last_interaction=Max('interactions__date')
    ).filter(
        Q(last_interaction__date__lt=cutoff) |
        Q(last_interaction__isnull=True)
    ).order_by('name')

    context = {
        'interactions': interactions,
        'interaction_summary': interaction_summary,
        'interaction_count': interactions.count(),
        'inactive_clients': inactive_clients,
        'inactive_count': inactive_clients.count(),
        'start_date': start_value,
        'end_date': end_value,
        'cutoff': cutoff,
    }

    return render(request, 'crm/reports.html', context)
