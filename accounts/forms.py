"""Forms for user registration, login, and role management."""

from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from .models import User


class VolunteerRegistrationForm(UserCreationForm):
    """Public registration form that creates Volunteer accounts securely."""

    first_name = forms.CharField(
        max_length=100,
        required=True,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'First name'}),
    )
    last_name = forms.CharField(
        max_length=100,
        required=True,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Last name'}),
    )
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'you@example.org'}),
    )
    phone = forms.CharField(
        max_length=20,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+1 555-0100'}),
    )
    skills = forms.CharField(
        max_length=255,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'First Aid, Logistics, Setup...'}),
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'phone', 'skills')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Choose a username'})
        self.fields['password1'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Create a strong password'})
        self.fields['password2'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Confirm your password'})

    def save(self, commit=True):
        user = super().save(commit=False)
        # Always enforce Volunteer role on self-registration.
        user.role = User.ROLE_VOLUNTEER
        if commit:
            user.save()
        return user


class LoginForm(AuthenticationForm):
    """Styled authentication form for VolunteerConnect login."""

    username = forms.CharField(
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Username', 'autofocus': True})
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Password'})
    )


class UserRoleUpdateForm(forms.ModelForm):
    """Admin-only form to update a user's role and active status."""

    class Meta:
        model = User
        fields = ('role', 'is_active')
        widgets = {
            'role': forms.Select(attrs={'class': 'form-select form-select-sm'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }
