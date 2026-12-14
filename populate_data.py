
import os
import django
import random
from datetime import timedelta

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "crm_system.settings")
django.setup()

from django.contrib.auth.models import User, Group
from django.utils import timezone
from crm.models import Client, Interaction, Task

# Optional: remove previous demo data before recreating it.
# Uncomment these lines if you want to reset the demo records.
# Task.objects.all().delete()
# Interaction.objects.all().delete()
# Client.objects.all().delete()

random.seed(11)

# Create demo users and assign roles.
user_data = [
    ("manager_demo", "Manager"),
    ("sales_demo1", "Sales Employee"),
    ("sales_demo2", "Sales Employee"),
    ("readonly_demo", "Read-Only Employee"),
]

users = {}

for username, group_name in user_data:
    user, created = User.objects.get_or_create(
        username=username,
        defaults={"email": f"{username}@example.com"}
    )
    if created:
        user.set_password("DemoPass123!")
        user.save()

    group = Group.objects.filter(name=group_name).first()
    if group:
        user.groups.add(group)

    users[username] = user

manager = users["manager_demo"]
sales_users = [users["sales_demo1"], users["sales_demo2"]]

# Fictional clients.
client_data = [
    ("Alpha Solutions", "company", "contact@alpha.example", "+359 88 100 0001", "Sofia", "current"),
    ("Bright Office", "company", "office@bright.example", "+359 88 100 0002", "Plovdiv", "potential"),
    ("Ivan Petrov", "person", "ivan.petrov@example.com", "+359 88 100 0003", "Stara Zagora", "current"),
    ("Green Market", "company", "info@greenmarket.example", "+359 88 100 0004", "Burgas", "potential"),
    ("Maria Ivanova", "person", "maria.ivanova@example.com", "+359 88 100 0005", "Sofia", "former"),
    ("TechPoint Ltd", "company", "office@techpoint.example", "+359 88 100 0006", "Varna", "current"),
    ("Daniel Georgiev", "person", "daniel.georgiev@example.com", "+359 88 100 0007", "Ruse", "potential"),
    ("City Pharmacy", "company", "contact@citypharmacy.example", "+359 88 100 0008", "Plovdiv", "current"),
    ("Elena Dimitrova", "person", "elena.d@example.com", "+359 88 100 0009", "Stara Zagora", "potential"),
    ("Nova Trade", "company", "sales@novatrade.example", "+359 88 100 0010", "Sofia", "current"),
    ("Smart Build", "company", "info@smartbuild.example", "+359 88 100 0011", "Burgas", "former"),
    ("Georgi Nikolov", "person", "georgi.n@example.com", "+359 88 100 0012", "Varna", "current"),
    ("Digital Start", "company", "hello@digitalstart.example", "+359 88 100 0013", "Ruse", "potential"),
    ("Petya Koleva", "person", "petya.k@example.com", "+359 88 100 0014", "Plovdiv", "current"),
    ("West Consulting", "company", "contact@westconsulting.example", "+359 88 100 0015", "Sofia", "potential"),
]

clients = []

for name, client_type, email, phone, city, status in client_data:
    client, created = Client.objects.get_or_create(
        email=email,
        defaults={
            "name": name,
            "client_type": client_type,
            "phone": phone,
            "address": city,
            "status": status,
            "notes": f"Demo client record for {name}.",
            "assigned_to": random.choice(sales_users),
        }
    )
    clients.append(client)

# Fictional interaction examples.
interaction_types = ["call", "meeting", "email", "order", "other"]

descriptions = [
    "Initial contact with the client.",
    "Discussed service requirements and expectations.",
    "Sent a commercial offer by email.",
    "Follow-up regarding the proposed solution.",
    "Reviewed the current project status.",
    "Discussed a possible future collaboration.",
]

for i in range(30):
    client = random.choice(clients)
    days_ago = random.randint(0, 60)

    Interaction.objects.create(
        client=client,
        interaction_type=random.choice(interaction_types),
        date=timezone.now() - timedelta(days=days_ago),
        description=random.choice(descriptions),
        results="The discussion was completed successfully.",
        next_steps="Contact the client for a follow-up.",
        created_by=random.choice(sales_users),
    )

# Tasks with a mix of overdue, upcoming and completed examples.
task_titles = [
    "Call client for feedback",
    "Prepare commercial offer",
    "Send project proposal",
    "Schedule follow-up meeting",
    "Confirm service requirements",
    "Review client documentation",
    "Discuss contract conditions",
    "Send invoice information",
]

for i in range(15):
    client = random.choice(clients)
    status = "completed" if i % 4 == 0 else "pending"

    if i < 4:
        due_date = timezone.now() - timedelta(days=random.randint(1, 10))
    else:
        due_date = timezone.now() + timedelta(days=random.randint(1, 20))

    Task.objects.create(
        client=client,
        title=random.choice(task_titles),
        description="Demo task created for testing ClientFlow CRM.",
        due_date=due_date,
        status=status,
        completed_at=timezone.now() if status == "completed" else None,
        created_by=random.choice(sales_users),
    )

print("Demo data created successfully!")
print(f"Clients: {Client.objects.count()}")
print(f"Interactions: {Interaction.objects.count()}")
print(f"Tasks: {Task.objects.count()}")
