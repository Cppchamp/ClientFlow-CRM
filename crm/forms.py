
from django import forms
from .models import Client


class ClientForm(forms.ModelForm):

    class Meta:
        model = Client

        fields = [
            'name',
            'client_type',
            'email',
            'phone',
            'address',
            'status',
            'notes',
            'assigned_to',
        ]

        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter client name'
            }),

            'client_type': forms.Select(attrs={
                'class': 'form-select'
            }),

            'email': forms.EmailInput(attrs={
                'class': 'form-control',
                'placeholder': 'example@email.com'
            }),

            'phone': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': '+359 888 123 456'
            }),

            'address': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 2,
                'placeholder': 'Enter address'
            }),

            'status': forms.Select(attrs={
                'class': 'form-select'
            }),

            'notes': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Additional information about this client'
            }),

            'assigned_to': forms.Select(attrs={
                'class': 'form-select'
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields['assigned_to'].required = False
        self.fields['assigned_to'].empty_label = 'Unassigned'




from django import forms
from .models import Interaction


class InteractionForm(forms.ModelForm):
    class Meta:
        model = Interaction
        fields = [
            'client',
            'interaction_type',
            'date',
            'description',
            'results',
            'next_steps',
        ]

        widgets = {
            'client': forms.Select(attrs={
                'class': 'form-select'
            }),
            'interaction_type': forms.Select(attrs={
                'class': 'form-select'
            }),
            'date': forms.DateTimeInput(attrs={
                'class': 'form-control datetime-picker',
                'placeholder': 'Select date and time',
                'autocomplete': 'off'
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Describe the interaction...'
            }),
            'results': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 2,
                'placeholder': 'What was the outcome?'
            }),
            'next_steps': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 2,
                'placeholder': 'What should happen next?'
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['date'].input_formats = [
            '%Y-%m-%dT%H:%M'
        ]

from django import forms
from .models import Client, Interaction, Task


class TaskForm(forms.ModelForm):
    class Meta:
        model = Task
        fields = [
            'client',
            'title',
            'description',
            'due_date',
        ]

        widgets = {
            'client': forms.Select(attrs={
                'class': 'form-select'
            }),
            'title': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter task title'
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Describe what needs to be done...'
            }),
            'due_date': forms.DateTimeInput(
                format='%Y-%m-%d %H:%M',
                attrs={
                    'class': 'form-control datetime-picker',
                    'placeholder': 'Select deadline',
                    'autocomplete': 'off'
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['due_date'].input_formats = [
            '%Y-%m-%d %H:%M'
        ]
