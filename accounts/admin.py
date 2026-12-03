from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import DoctorProfile, PatientProfile, User


@admin.register(User)
class MedLinkUserAdmin(UserAdmin):
    list_display = ('username', 'email', 'role', 'is_active')
    list_filter = ('role', 'is_active')
    fieldsets = UserAdmin.fieldsets + (
        ('MedLink', {'fields': ('role', 'phone', 'date_of_birth', 'gender', 'city')}),
    )


admin.site.register(DoctorProfile)
admin.site.register(PatientProfile)
