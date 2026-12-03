from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        PATIENT = 'patient', 'Patient'
        DOCTOR = 'doctor', 'Doctor'
        ADMIN = 'admin', 'Administrator'

    class Gender(models.TextChoices):
        MALE = 'M', 'Male'
        FEMALE = 'F', 'Female'
        OTHER = 'O', 'Other / prefer not to say'

    email = models.EmailField('email address', unique=True)
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.PATIENT)
    phone = models.CharField(max_length=30, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=1, choices=Gender.choices, blank=True)
    city = models.CharField(max_length=80, blank=True)

    def save(self, *args, **kwargs):
        # accounts made with `createsuperuser` are administrators
        if self.is_superuser:
            self.role = self.Role.ADMIN
        super().save(*args, **kwargs)

    @property
    def is_patient(self):
        return self.role == self.Role.PATIENT

    @property
    def is_doctor(self):
        return self.role == self.Role.DOCTOR

    @property
    def is_platform_admin(self):
        return self.role == self.Role.ADMIN

    @property
    def display_name(self):
        name = self.get_full_name().strip() or self.username
        return f'Dr. {name}' if self.is_doctor else name

    def __str__(self):
        return self.display_name


SPECIALTIES = [
    ('general', 'General medicine'),
    ('pediatrics', 'Pediatrics'),
    ('cardiology', 'Cardiology'),
    ('dermatology', 'Dermatology'),
    ('gynecology', 'Gynecology'),
    ('neurology', 'Neurology'),
    ('orthopedics', 'Orthopedics'),
    ('psychiatry', 'Psychiatry'),
    ('ent', 'ENT (ear, nose, throat)'),
    ('ophthalmology', 'Ophthalmology'),
    ('other', 'Other'),
]


class DoctorProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='doctor_profile')
    specialty = models.CharField(max_length=30, choices=SPECIALTIES, default='general')
    license_number = models.CharField(max_length=50, blank=True)
    years_experience = models.PositiveSmallIntegerField(default=0)
    bio = models.TextField(blank=True)

    def __str__(self):
        return f'{self.user} - {self.get_specialty_display()}'


class PatientProfile(models.Model):
    BLOOD_TYPES = [(b, b) for b in ('A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-')]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='patient_profile')
    blood_type = models.CharField(max_length=3, choices=BLOOD_TYPES, blank=True)
    allergies = models.TextField(blank=True)
    chronic_conditions = models.TextField(blank=True)
    emergency_contact = models.CharField(max_length=120, blank=True)

    def __str__(self):
        return f'Patient file of {self.user}'
