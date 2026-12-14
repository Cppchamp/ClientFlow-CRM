
from django.contrib import admin
from .models import Client, Interaction, Task


@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ('name', 'client_type', 'status', 'email', 'phone')
    list_filter = ('client_type', 'status')
    search_fields = ('name', 'email', 'phone')


@admin.register(Interaction)
class InteractionAdmin(admin.ModelAdmin):
    list_display = ('client', 'interaction_type', 'date')
    list_filter = ('interaction_type', 'date')
    search_fields = ('client__name', 'description')


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ('title', 'client', 'due_date', 'status')
    list_filter = ('status', 'due_date')
    search_fields = ('title', 'client__name')
