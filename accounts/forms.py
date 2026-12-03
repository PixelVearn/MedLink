from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import SPECIALTIES, DoctorProfile, PatientProfile, User


class _DateInput(forms.DateInput):
    input_type = 'date'

    def __init__(self, **kw):
        super().__init__(format='%Y-%m-%d', **kw)


class BaseSignupForm(UserCreationForm):
    role = None

    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'phone')
        widgets = {}

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        for f in ('first_name', 'last_name', 'email'):
            self.fields[f].required = True

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = self.role
        if commit:
            user.save()
        return user


class PatientSignupForm(BaseSignupForm):
    role = User.Role.PATIENT

    class Meta(BaseSignupForm.Meta):
        fields = BaseSignupForm.Meta.fields + ('date_of_birth', 'gender')
        widgets = {'date_of_birth': _DateInput()}


class DoctorSignupForm(BaseSignupForm):
    role = User.Role.DOCTOR
    specialty = forms.ChoiceField(choices=SPECIALTIES)
    license_number = forms.CharField(max_length=50, label='Medical license number')
    years_experience = forms.IntegerField(min_value=0, max_value=70, initial=0)

    def save(self, commit=True):
        user = super().save(commit)
        if commit:
            DoctorProfile.objects.update_or_create(user=user, defaults={
                'specialty': self.cleaned_data['specialty'],
                'license_number': self.cleaned_data['license_number'],
                'years_experience': self.cleaned_data['years_experience'],
            })
        return user


class UserForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'email', 'phone', 'date_of_birth', 'gender', 'city')
        widgets = {'date_of_birth': _DateInput()}


class PatientProfileForm(forms.ModelForm):
    class Meta:
        model = PatientProfile
        fields = ('blood_type', 'allergies', 'chronic_conditions', 'emergency_contact')
        widgets = {'allergies': forms.Textarea(attrs={'rows': 2}),
                   'chronic_conditions': forms.Textarea(attrs={'rows': 2})}


class DoctorProfileForm(forms.ModelForm):
    class Meta:
        model = DoctorProfile
        fields = ('specialty', 'license_number', 'years_experience', 'bio')
        widgets = {'bio': forms.Textarea(attrs={'rows': 4})}
