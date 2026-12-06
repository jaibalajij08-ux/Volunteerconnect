"""Forms for managing Zones, Events, and Shifts."""

from django import forms

from accounts.models import User

from .models import Event, Shift, Zone


class ZoneForm(forms.ModelForm):
    """Form for Administrators to create or update operational zones."""

    class Meta:
        model = Zone
        fields = ('name', 'code', 'location_area', 'lead', 'description')
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., North Community Zone'}),
            'code': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., ZN-NORTH'}),
            'location_area': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Districts or neighborhoods'}),
            'lead': forms.Select(attrs={'class': 'form-select'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Zone responsibilities and coverage...'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['lead'].queryset = User.objects.filter(role=User.ROLE_ZONE_LEAD, is_active=True)
        self.fields['lead'].required = False
        self.fields['lead'].empty_label = '-- Unassigned --'


class EventForm(forms.ModelForm):
    """Form for Organizers and Administrators to create or edit events."""

    class Meta:
        model = Event
        fields = ('title', 'zone', 'location', 'start_date', 'end_date', 'status', 'description')
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., City Park Cleanup Drive'}),
            'zone': forms.Select(attrs={'class': 'form-select'}),
            'location': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Street address or venue'}),
            'start_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'end_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'Describe event goals, equipment, and check-in instructions...'}),
        }


class ShiftForm(forms.ModelForm):
    """Form for creating and updating volunteer shifts."""

    class Meta:
        model = Shift
        fields = ('event', 'zone', 'title', 'date', 'start_time', 'end_time', 'capacity', 'status', 'description')
        widgets = {
            'event': forms.Select(attrs={'class': 'form-select'}),
            'zone': forms.Select(attrs={'class': 'form-select'}),
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., Registration Desk Morning'}),
            'date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'start_time': forms.TimeInput(attrs={'class': 'form-control', 'type': 'time'}),
            'end_time': forms.TimeInput(attrs={'class': 'form-control', 'type': 'time'}),
            'capacity': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Shift duties and supervisor notes...'}),
        }
