from datetime import timedelta

from django.contrib.auth.models import Group, Permission, User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.test import Client as WebClient
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .forms import ClientForm, InteractionForm, TaskForm
from .models import Client, Interaction, Task

PASSWORD = 'pass12345'
EMPLOYEE_PERMS = ('add_client', 'view_client', 'view_interaction')


def make_user(username, perms=EMPLOYEE_PERMS, staff=False, group=None):
    user = User.objects.create_user(
        username=username,
        password=PASSWORD,
        is_staff=staff,
    )
    for codename in perms:
        user.user_permissions.add(
            Permission.objects.get(
                codename=codename,
                content_type__app_label='crm',
            )
        )
    if group:
        user.groups.add(Group.objects.get_or_create(name=group)[0])
    return user


class CrmTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.alice = make_user('alice')
        cls.bob = make_user('bob')
        cls.manager = make_user('manager', group='Manager')
        cls.boss = make_user('boss', group='Administrator')
        cls.root = User.objects.create_superuser(
            'root', 'root@example.com', PASSWORD
        )
        cls.nobody = make_user('nobody', perms=())

        cls.alice_client = Client.objects.create(
            name='Alpha Ltd',
            client_type='company',
            status='current',
            email='alpha@example.com',
            phone='+359 888 111 111',
            assigned_to=cls.alice,
        )
        cls.bob_client = Client.objects.create(
            name='Beta Person',
            status='potential',
            email='beta@example.com',
            phone='+359 888 222 222',
            assigned_to=cls.bob,
        )
        cls.free_client = Client.objects.create(name='Gamma Unassigned')

    def login(self, user):
        self.client.login(username=user.username, password=PASSWORD)

    def add_interaction(self, client, days_ago=0, kind='call', text='Talk'):
        return Interaction.objects.create(
            client=client,
            interaction_type=kind,
            date=timezone.now() - timedelta(days=days_ago),
            description=text,
        )

    def add_task(self, client, offset_days, status='pending', title='Task'):
        return Task.objects.create(
            client=client,
            title=title,
            due_date=timezone.now() + timedelta(days=offset_days),
            status=status,
        )


class ModelTests(CrmTestCase):

    def test_client_defaults(self):
        client = Client.objects.create(name='Defaults')
        self.assertEqual(client.client_type, 'person')
        self.assertEqual(client.status, 'potential')
        self.assertIsNone(client.assigned_to)

    def test_string_representations(self):
        interaction = self.add_interaction(self.alice_client)
        task = self.add_task(self.alice_client, 1, title='Call back')
        self.assertEqual(str(self.alice_client), 'Alpha Ltd')
        self.assertEqual(str(interaction), 'Call - Alpha Ltd')
        self.assertEqual(str(task), 'Call back - Alpha Ltd')

    def test_clients_are_ordered_by_name(self):
        names = list(Client.objects.values_list('name', flat=True))
        self.assertEqual(names, sorted(names))

    def test_interactions_are_ordered_newest_first(self):
        old = self.add_interaction(self.alice_client, days_ago=5)
        new = self.add_interaction(self.alice_client, days_ago=1)
        self.assertEqual(list(Interaction.objects.all()), [new, old])

    def test_tasks_are_ordered_by_due_date(self):
        late = self.add_task(self.alice_client, 5)
        soon = self.add_task(self.alice_client, 1)
        self.assertEqual(list(Task.objects.all()), [soon, late])

    def test_name_length_boundary(self):
        Client(name='a' * 200).full_clean()
        with self.assertRaises(ValidationError):
            Client(name='a' * 201).full_clean()

    def test_deleting_client_removes_related_records(self):
        self.add_interaction(self.alice_client)
        self.add_task(self.alice_client, 1)
        self.alice_client.delete()
        self.assertEqual(Interaction.objects.count(), 0)
        self.assertEqual(Task.objects.count(), 0)

    def test_deleting_user_keeps_client_unassigned(self):
        self.alice.delete()
        self.alice_client.refresh_from_db()
        self.assertIsNone(self.alice_client.assigned_to)


class FormTests(CrmTestCase):

    def client_data(self, **extra):
        data = {'name': 'Valid', 'client_type': 'person', 'status': 'potential'}
        data.update(extra)
        return data

    def test_client_form_accepts_minimal_data(self):
        self.assertTrue(ClientForm(self.client_data()).is_valid())

    def test_client_form_requires_name(self):
        self.assertFalse(ClientForm(self.client_data(name='')).is_valid())

    def test_client_form_rejects_invalid_email(self):
        form = ClientForm(self.client_data(email='not-an-email'))
        self.assertIn('email', form.errors)

    def test_client_form_phone_length_boundary(self):
        self.assertTrue(ClientForm(self.client_data(phone='1' * 30)).is_valid())
        self.assertFalse(ClientForm(self.client_data(phone='1' * 31)).is_valid())

    def test_client_form_rejects_unknown_status(self):
        self.assertFalse(ClientForm(self.client_data(status='vip')).is_valid())

    def test_interaction_form_accepts_picker_format(self):
        data = {
            'client': self.alice_client.pk,
            'interaction_type': 'call',
            'date': '2026-12-14 10:30',
            'description': 'Talk',
        }
        self.assertTrue(InteractionForm(data).is_valid())

    def test_interaction_form_requires_description(self):
        data = {
            'client': self.alice_client.pk,
            'interaction_type': 'call',
            'date': '2026-12-14 10:30',
            'description': '',
        }
        self.assertIn('description', InteractionForm(data).errors)

    def test_task_form_accepts_picker_format(self):
        data = {
            'client': self.alice_client.pk,
            'title': 'Follow up',
            'due_date': '2026-12-14 10:30',
        }
        self.assertTrue(TaskForm(data).is_valid())

    def test_task_form_rejects_wrong_date_format(self):
        data = {
            'client': self.alice_client.pk,
            'title': 'Follow up',
            'due_date': '14.12.2026 10:30',
        }
        self.assertIn('due_date', TaskForm(data).errors)


class AccessControlTests(CrmTestCase):

    def urls(self):
        pk = self.alice_client.pk
        return [
            reverse('dashboard'),
            reverse('client_list'),
            reverse('client_create'),
            reverse('client_detail', args=[pk]),
            reverse('interaction_list'),
            reverse('task_list'),
            reverse('reports'),
        ]

    def test_anonymous_user_is_redirected_to_login(self):
        for url in self.urls():
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302, url)
            self.assertIn('/accounts/login/', response['Location'])

    def test_user_without_permission_gets_403(self):
        self.login(self.nobody)
        for url in self.urls():
            self.assertEqual(self.client.get(url).status_code, 403, url)

    def test_employee_sees_only_assigned_clients(self):
        self.login(self.alice)
        response = self.client.get(reverse('client_list'))
        self.assertEqual(list(response.context['clients']), [self.alice_client])

    def test_employee_gets_404_for_foreign_client(self):
        self.login(self.alice)
        pk = self.bob_client.pk
        for name in ('client_detail', 'client_edit', 'client_delete'):
            response = self.client.get(reverse(name, args=[pk]))
            self.assertEqual(response.status_code, 404, name)

    def test_employee_cannot_delete_foreign_client(self):
        self.login(self.alice)
        self.client.post(reverse('client_delete', args=[self.bob_client.pk]))
        self.assertTrue(Client.objects.filter(pk=self.bob_client.pk).exists())

    def test_manager_sees_all_clients(self):
        self.login(self.manager)
        response = self.client.get(reverse('client_list'))
        self.assertEqual(len(response.context['clients']), 3)

    def test_administrator_group_sees_all_clients(self):
        self.login(self.boss)
        response = self.client.get(reverse('client_list'))
        self.assertEqual(len(response.context['clients']), 3)

    def test_superuser_sees_all_clients(self):
        self.login(self.root)
        response = self.client.get(reverse('client_list'))
        self.assertEqual(len(response.context['clients']), 3)

    def test_employee_sees_only_own_interactions(self):
        self.add_interaction(self.alice_client, text='mine')
        self.add_interaction(self.bob_client, text='theirs')
        self.login(self.alice)
        response = self.client.get(reverse('interaction_list'))
        texts = [i.description for i in response.context['interactions']]
        self.assertEqual(texts, ['mine'])

    def test_employee_sees_only_own_tasks(self):
        self.add_task(self.alice_client, 1, title='mine')
        self.add_task(self.bob_client, 1, title='theirs')
        self.login(self.alice)
        response = self.client.get(reverse('task_list'))
        titles = [t.title for t in response.context['tasks']]
        self.assertEqual(titles, ['mine'])

    def test_employee_cannot_record_interaction_for_foreign_client(self):
        self.login(self.alice)
        response = self.client.post(reverse('interaction_create'), {
            'client': self.bob_client.pk,
            'interaction_type': 'call',
            'date': '2026-12-14 10:30',
            'description': 'Talk',
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Interaction.objects.count(), 0)

    def test_employee_cannot_create_task_for_foreign_client(self):
        self.login(self.alice)
        response = self.client.post(reverse('task_create'), {
            'client': self.bob_client.pk,
            'title': 'Follow up',
            'due_date': '2026-12-14 10:30',
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Task.objects.count(), 0)

    def test_admin_site_is_closed_to_non_staff(self):
        self.login(self.alice)
        response = self.client.get('/admin/')
        self.assertEqual(response.status_code, 302)
        self.assertIn('/admin/login/', response['Location'])


class ClientViewTests(CrmTestCase):

    def post_data(self, **extra):
        data = {
            'name': 'New Client',
            'client_type': 'person',
            'status': 'current',
            'email': 'new@example.com',
        }
        data.update(extra)
        return data

    def test_employee_creates_client_assigned_to_self(self):
        self.login(self.alice)
        response = self.client.post(
            reverse('client_create'),
            self.post_data(assigned_to=self.bob.pk),
        )
        self.assertRedirects(response, reverse('client_list'))
        created = Client.objects.get(name='New Client')
        self.assertEqual(created.assigned_to, self.alice)

    def test_staff_user_can_choose_assignee(self):
        staff = make_user('staffer', staff=True)
        self.client.login(username='staffer', password=PASSWORD)
        self.client.post(
            reverse('client_create'),
            self.post_data(assigned_to=self.bob.pk),
        )
        created = Client.objects.get(name='New Client')
        self.assertEqual(created.assigned_to, self.bob)

    def test_invalid_client_is_not_saved(self):
        self.login(self.alice)
        response = self.client.post(
            reverse('client_create'),
            self.post_data(name=''),
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Client.objects.filter(email='new@example.com').exists())

    def test_edit_updates_client(self):
        self.login(self.alice)
        self.client.post(
            reverse('client_edit', args=[self.alice_client.pk]),
            self.post_data(name='Renamed'),
        )
        self.alice_client.refresh_from_db()
        self.assertEqual(self.alice_client.name, 'Renamed')

    def test_delete_get_only_asks_for_confirmation(self):
        self.login(self.alice)
        response = self.client.get(
            reverse('client_delete', args=[self.alice_client.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(Client.objects.filter(pk=self.alice_client.pk).exists())

    def test_delete_post_removes_client(self):
        self.login(self.alice)
        self.client.post(reverse('client_delete', args=[self.alice_client.pk]))
        self.assertFalse(Client.objects.filter(pk=self.alice_client.pk).exists())

    def search(self, user, **params):
        self.login(user)
        response = self.client.get(reverse('client_list'), params)
        return [c.name for c in response.context['clients']]

    def test_search_by_name_is_case_insensitive(self):
        self.assertEqual(self.search(self.manager, search='alpha'), ['Alpha Ltd'])

    def test_search_by_email(self):
        self.assertEqual(self.search(self.manager, search='beta@'), ['Beta Person'])

    def test_search_by_phone(self):
        self.assertEqual(self.search(self.manager, search='222 222'), ['Beta Person'])

    def test_search_ignores_surrounding_whitespace(self):
        self.assertEqual(self.search(self.manager, search='  alpha  '), ['Alpha Ltd'])

    def test_filter_by_status_and_type(self):
        self.assertEqual(self.search(self.manager, status='current'), ['Alpha Ltd'])
        self.assertEqual(self.search(self.manager, client_type='company'), ['Alpha Ltd'])
        self.assertEqual(
            self.search(self.manager, status='former'), []
        )

    def test_empty_search_returns_all_visible_clients(self):
        self.assertEqual(len(self.search(self.manager, search='')), 3)


class InteractionViewTests(CrmTestCase):

    def post_data(self, **extra):
        data = {
            'client': self.alice_client.pk,
            'interaction_type': 'meeting',
            'date': '2026-12-14 10:30',
            'description': 'Contract discussion',
        }
        data.update(extra)
        return data

    def test_create_sets_author_and_redirects_to_client(self):
        self.login(self.alice)
        response = self.client.post(reverse('interaction_create'), self.post_data())
        self.assertRedirects(
            response, reverse('client_detail', args=[self.alice_client.pk])
        )
        interaction = Interaction.objects.get()
        self.assertEqual(interaction.created_by, self.alice)

    def test_create_form_is_prefilled_from_query_string(self):
        self.login(self.alice)
        response = self.client.get(
            reverse('interaction_create'), {'client': self.alice_client.pk}
        )
        self.assertEqual(
            str(response.context['form'].initial['client']),
            str(self.alice_client.pk),
        )

    def test_list_search_and_type_filter(self):
        self.add_interaction(self.alice_client, kind='call', text='Pricing')
        self.add_interaction(self.alice_client, kind='email', text='Offer')
        self.login(self.alice)
        found = self.client.get(reverse('interaction_list'), {'search': 'pric'})
        self.assertEqual(len(found.context['interactions']), 1)
        typed = self.client.get(reverse('interaction_list'), {'type': 'email'})
        self.assertEqual(len(typed.context['interactions']), 1)

    def test_edit_updates_interaction(self):
        interaction = self.add_interaction(self.alice_client)
        self.login(self.alice)
        self.client.post(
            reverse('interaction_edit', args=[interaction.pk]),
            self.post_data(description='Updated'),
        )
        interaction.refresh_from_db()
        self.assertEqual(interaction.description, 'Updated')

    def test_delete_requires_post(self):
        interaction = self.add_interaction(self.alice_client)
        self.login(self.alice)
        self.client.get(reverse('interaction_delete', args=[interaction.pk]))
        self.assertEqual(Interaction.objects.count(), 1)
        self.client.post(reverse('interaction_delete', args=[interaction.pk]))
        self.assertEqual(Interaction.objects.count(), 0)


class TaskViewTests(CrmTestCase):

    def test_create_sets_author(self):
        self.login(self.alice)
        response = self.client.post(reverse('task_create'), {
            'client': self.alice_client.pk,
            'title': 'Send offer',
            'due_date': '2026-12-20 09:00',
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Task.objects.get().created_by, self.alice)

    def test_complete_marks_task_and_sets_timestamp(self):
        task = self.add_task(self.alice_client, 1)
        self.login(self.alice)
        self.client.post(reverse('task_complete', args=[task.pk]))
        task.refresh_from_db()
        self.assertEqual(task.status, 'completed')
        self.assertIsNotNone(task.completed_at)

    def test_complete_ignores_get_requests(self):
        task = self.add_task(self.alice_client, 1)
        self.login(self.alice)
        self.client.get(reverse('task_complete', args=[task.pk]))
        task.refresh_from_db()
        self.assertEqual(task.status, 'pending')

    def test_employee_cannot_complete_foreign_task(self):
        task = self.add_task(self.bob_client, 1)
        self.login(self.alice)
        response = self.client.post(reverse('task_complete', args=[task.pk]))
        self.assertEqual(response.status_code, 404)

    def test_postpone_future_task_adds_one_day(self):
        task = self.add_task(self.alice_client, 2)
        original = task.due_date
        self.login(self.alice)
        self.client.post(reverse('task_postpone', args=[task.pk]))
        task.refresh_from_db()
        self.assertEqual(task.due_date, original + timedelta(days=1))

    def test_postpone_overdue_task_starts_from_now(self):
        task = self.add_task(self.alice_client, -5)
        self.login(self.alice)
        before = timezone.now()
        self.client.post(reverse('task_postpone', args=[task.pk]))
        task.refresh_from_db()
        self.assertGreaterEqual(task.due_date, before + timedelta(days=1))
        self.assertLess(task.due_date, before + timedelta(days=1, minutes=5))

    def test_postpone_leaves_completed_task_unchanged(self):
        task = self.add_task(self.alice_client, 2, status='completed')
        original = task.due_date
        self.login(self.alice)
        self.client.post(reverse('task_postpone', args=[task.pk]))
        task.refresh_from_db()
        self.assertEqual(task.due_date, original)

    def test_postpone_ignores_get_requests(self):
        task = self.add_task(self.alice_client, 2)
        original = task.due_date
        self.login(self.alice)
        self.client.get(reverse('task_postpone', args=[task.pk]))
        task.refresh_from_db()
        self.assertEqual(task.due_date, original)

    def test_task_list_counters(self):
        self.add_task(self.alice_client, 2)
        self.add_task(self.alice_client, -2)
        self.add_task(self.alice_client, -3, status='completed')
        self.login(self.alice)
        context = self.client.get(reverse('task_list')).context
        self.assertEqual(context['pending_count'], 2)
        self.assertEqual(context['completed_count'], 1)
        self.assertEqual(context['overdue_count'], 1)


class DashboardTests(CrmTestCase):

    def test_client_counters_by_status(self):
        self.login(self.manager)
        context = self.client.get(reverse('dashboard')).context
        self.assertEqual(context['total_clients'], 3)
        self.assertEqual(context['current_clients'], 1)
        self.assertEqual(context['potential_clients'], 2)
        self.assertEqual(context['former_clients'], 0)

    def test_employee_counters_cover_only_own_clients(self):
        self.login(self.alice)
        context = self.client.get(reverse('dashboard')).context
        self.assertEqual(context['total_clients'], 1)

    def test_overdue_counter_ignores_completed_tasks(self):
        self.add_task(self.alice_client, -1)
        self.add_task(self.alice_client, -2)
        self.add_task(self.alice_client, -3, status='completed')
        self.login(self.alice)
        context = self.client.get(reverse('dashboard')).context
        self.assertEqual(context['overdue_tasks'], 2)

    def test_upcoming_tasks_are_limited_to_five_and_sorted(self):
        for day in range(1, 8):
            self.add_task(self.alice_client, day)
        self.add_task(self.alice_client, 1, status='completed')
        self.login(self.alice)
        upcoming = list(self.client.get(reverse('dashboard')).context['upcoming_tasks'])
        self.assertEqual(len(upcoming), 5)
        dates = [t.due_date for t in upcoming]
        self.assertEqual(dates, sorted(dates))
        self.assertTrue(all(t.status == 'pending' for t in upcoming))

    def test_recent_interactions_are_limited_to_five(self):
        for day in range(7):
            self.add_interaction(self.alice_client, days_ago=day)
        self.login(self.alice)
        context = self.client.get(reverse('dashboard')).context
        self.assertEqual(len(context['recent_interactions']), 5)
        self.assertEqual(context['total_interactions'], 7)


class ReportTests(CrmTestCase):

    def inactive_names(self, user, **params):
        self.login(user)
        context = self.client.get(reverse('reports'), params).context
        return [c.name for c in context['inactive_clients']]

    def test_clients_without_interactions_are_inactive(self):
        names = self.inactive_names(self.manager)
        self.assertEqual(len(names), 3)

    def test_recent_interaction_makes_client_active(self):
        self.add_interaction(self.alice_client, days_ago=5)
        self.assertNotIn('Alpha Ltd', self.inactive_names(self.manager))

    def test_inactivity_boundary_at_thirty_days(self):
        self.add_interaction(self.alice_client, days_ago=30)
        self.add_interaction(self.bob_client, days_ago=31)
        names = self.inactive_names(self.manager)
        self.assertNotIn('Alpha Ltd', names)
        self.assertIn('Beta Person', names)

    def test_summary_counts_interactions_by_type(self):
        self.add_interaction(self.alice_client, kind='call')
        self.add_interaction(self.alice_client, kind='call')
        self.add_interaction(self.alice_client, kind='meeting')
        self.login(self.manager)
        context = self.client.get(reverse('reports')).context
        summary = {r['interaction_type']: r['total'] for r in context['interaction_summary']}
        self.assertEqual(summary, {'call': 2, 'meeting': 1})
        self.assertEqual(context['interaction_count'], 3)

    def test_date_range_is_inclusive(self):
        today = timezone.localdate()
        self.add_interaction(self.alice_client, days_ago=10)
        self.add_interaction(self.alice_client, days_ago=5)
        self.add_interaction(self.alice_client, days_ago=0)
        self.login(self.manager)
        start = today - timedelta(days=10)
        end = today - timedelta(days=5)
        context = self.client.get(reverse('reports'), {
            'start_date': start.isoformat(),
            'end_date': end.isoformat(),
        }).context
        self.assertEqual(context['interaction_count'], 2)

    def test_malformed_date_is_ignored(self):
        self.add_interaction(self.alice_client)
        self.login(self.manager)
        response = self.client.get(reverse('reports'), {'start_date': 'abc'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['interaction_count'], 1)

    def test_employee_report_covers_only_own_data(self):
        self.add_interaction(self.alice_client)
        self.add_interaction(self.bob_client)
        self.login(self.alice)
        context = self.client.get(reverse('reports')).context
        self.assertEqual(context['interaction_count'], 1)
        self.assertEqual(context['inactive_count'], 0)

    def test_report_requires_view_permissions(self):
        limited = make_user('limited', perms=('add_client',))
        self.client.login(username='limited', password=PASSWORD)
        self.assertEqual(self.client.get(reverse('reports')).status_code, 403)


class SecurityTests(CrmTestCase):

    def test_post_without_csrf_token_is_rejected(self):
        strict = WebClient(enforce_csrf_checks=True)
        strict.force_login(self.alice)
        response = strict.post(reverse('client_create'), {'name': 'No token'})
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Client.objects.filter(name='No token').exists())

    def test_login_form_contains_csrf_token(self):
        response = self.client.get('/accounts/login/')
        self.assertContains(response, 'csrfmiddlewaretoken')

    def test_script_in_client_name_is_escaped(self):
        payload = '<script>alert(1)</script>'
        Client.objects.create(name=payload, assigned_to=self.alice)
        self.login(self.alice)
        pk = Client.objects.get(name=payload).pk
        for url in (reverse('client_list'), reverse('client_detail', args=[pk])):
            response = self.client.get(url)
            self.assertNotContains(response, payload)
            self.assertContains(response, '&lt;script&gt;')

    def test_sql_injection_in_search_returns_nothing(self):
        self.login(self.manager)
        for text in ("' OR '1'='1", "x'; DROP TABLE crm_client; -- "):
            response = self.client.get(reverse('client_list'), {'search': text})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(len(response.context['clients']), 0)
        self.assertEqual(Client.objects.count(), 3)

    def test_passwords_are_stored_hashed(self):
        self.assertTrue(self.alice.password.startswith('pbkdf2_sha256$'))
        self.assertNotIn(PASSWORD, self.alice.password)

    def test_weak_passwords_are_rejected(self):
        for weak in ('short', 'password123', '12345678901'):
            with self.assertRaises(ValidationError):
                validate_password(weak)

    def test_logout_requires_post(self):
        self.login(self.alice)
        self.assertEqual(self.client.get('/accounts/logout/').status_code, 405)
