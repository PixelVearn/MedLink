from django.conf import settings
from django.db import models

from accounts.models import SPECIALTIES


class Consultation(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'Waiting for a doctor'
        ACCEPTED = 'accepted', 'Accepted - doctor is reviewing'
        ANSWERED = 'answered', 'Answered'
        CLOSED = 'closed', 'Closed'

    class Severity(models.TextChoices):
        LOW = 'low', 'Mild'
        MEDIUM = 'medium', 'Moderate'
        HIGH = 'high', 'Severe'

    class Recommendation(models.TextChoices):
        ONLINE_OK = 'online_ok', 'Online care is enough'
        IN_PERSON = 'in_person', 'Book an in-person consultation'
        EMERGENCY = 'emergency', 'Go to the emergency room now'

    patient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                related_name='consultations')
    doctor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                               null=True, blank=True, related_name='handled_consultations')
    specialty = models.CharField('Preferred specialty', max_length=30, choices=SPECIALTIES,
                                 default='general')
    title = models.CharField(max_length=140)
    symptoms = models.TextField()
    duration = models.CharField('Since when?', max_length=80, blank=True,
                                help_text='e.g. 3 days, since this morning')
    severity = models.CharField(max_length=10, choices=Severity.choices, default=Severity.LOW)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING,
                              db_index=True)

    # doctor's answer
    response = models.TextField('Doctor\'s answer / advice', blank=True)
    recommendation = models.CharField(max_length=10, choices=Recommendation.choices, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    accepted_at = models.DateTimeField(null=True, blank=True)
    answered_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'#{self.pk} {self.title}'

    @property
    def is_open(self):
        return self.status != self.Status.CLOSED

    @property
    def chat_enabled(self):
        return self.status in (self.Status.ACCEPTED, self.Status.ANSWERED)


class Message(models.Model):
    consultation = models.ForeignKey(Consultation, on_delete=models.CASCADE,
                                     related_name='messages')
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']
