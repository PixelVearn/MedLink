from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import DoctorProfile, PatientProfile, User


@receiver(post_save, sender=User)
def create_profile(sender, instance, **kwargs):
    if instance.role == User.Role.DOCTOR:
        DoctorProfile.objects.get_or_create(user=instance)
    elif instance.role == User.Role.PATIENT:
        PatientProfile.objects.get_or_create(user=instance)
