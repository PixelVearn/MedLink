from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from .forms import (DoctorProfileForm, DoctorSignupForm, PatientProfileForm,
                    PatientSignupForm, UserForm)
from .models import DoctorProfile, PatientProfile


def home(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    return render(request, 'home.html')


def _signup(request, form_class, title):
    if request.user.is_authenticated:
        return redirect('dashboard')
    form = form_class(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, 'Welcome to MedLink! Your account has been created.')
        return redirect('dashboard')
    return render(request, 'accounts/signup.html', {'form': form, 'title': title})


def signup_patient(request):
    return _signup(request, PatientSignupForm, 'Create a patient account')


def signup_doctor(request):
    return _signup(request, DoctorSignupForm, 'Create a doctor account')


@login_required
def profile(request):
    user = request.user
    profile_form = None
    if user.is_patient:
        obj, _ = PatientProfile.objects.get_or_create(user=user)
        profile_form = PatientProfileForm(request.POST or None, instance=obj, prefix='p')
    elif user.is_doctor:
        obj, _ = DoctorProfile.objects.get_or_create(user=user)
        profile_form = DoctorProfileForm(request.POST or None, instance=obj, prefix='p')

    user_form = UserForm(request.POST or None, instance=user)
    if request.method == 'POST':
        if user_form.is_valid() and (profile_form is None or profile_form.is_valid()):
            user_form.save()
            if profile_form:
                profile_form.save()
            messages.success(request, 'Profile updated.')
            return redirect('profile')
    return render(request, 'accounts/profile.html',
                  {'user_form': user_form, 'profile_form': profile_form})


def permission_denied(request, exception=None):
    return render(request, '403.html', status=403)
