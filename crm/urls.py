
from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),

    # Clients
    path('clients/', views.client_list, name='client_list'),
    path('clients/add/', views.client_create, name='client_create'),
    path('clients/<int:pk>/', views.client_detail, name='client_detail'),
    path('clients/<int:pk>/edit/', views.client_edit, name='client_edit'),
    path('clients/<int:pk>/delete/', views.client_delete, name='client_delete'),

    # Interactions
    path('interactions/', views.interaction_list, name='interaction_list'),
    path('interactions/add/', views.interaction_create, name='interaction_create'),
    path(
        'interactions/<int:pk>/edit/',
        views.interaction_edit,
        name='interaction_edit'
    ),
    path(
        'interactions/<int:pk>/delete/',
        views.interaction_delete,
        name='interaction_delete'
    ),

    # Tasks
    path('tasks/', views.task_list, name='task_list'),
    path('tasks/add/', views.task_create, name='task_create'),
    path('tasks/<int:pk>/complete/', views.task_complete, name='task_complete'),
    path('tasks/<int:pk>/postpone/', views.task_postpone, name='task_postpone'),

    # Reports
    path('reports/', views.reports, name='reports'),
]
