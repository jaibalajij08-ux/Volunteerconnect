"""Forms for publishing Organizer and Administrator announcements."""

from django import forms

from .models import Announcement


class AnnouncementForm(forms.ModelForm):
    """Form to publish an operational announcement."""

    class Meta:
        model = Announcement
        fields = ('title', 'priority', 'event', 'zone', 'message', 'is_active')
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Announcement headline'}),
            'priority': forms.Select(attrs={'class': 'form-select'}),
            'event': forms.Select(attrs={'class': 'form-select'}),
            'zone': forms.Select(attrs={'class': 'form-select'}),
            'message': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'Share check-in updates, weather alerts, or shift reminders...'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['event'].required = False
        self.fields['event'].empty_label = '-- All Events --'
        self.fields['zone'].required = False
        self.fields['zone'].empty_label = '-- All Zones --'
