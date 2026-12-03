from django.core.management.base import BaseCommand

from accounts.models import User
from consultations.models import Consultation


class Command(BaseCommand):
    help = 'Create demo admin, doctors, patients and a few consultations (password: demo12345).'

    def handle(self, *args, **opts):
        pw = 'demo12345'
        if not User.objects.filter(username='admin').exists():
            User.objects.create_superuser('admin', 'admin@medlink.test', pw, first_name='Site', last_name='Admin')
        people = [('dr_amel', 'doctor', 'Amel', 'Ben Salah', 'general'),
                  ('dr_karim', 'doctor', 'Karim', 'Trabelsi', 'cardiology'),
                  ('sami', 'patient', 'Sami', 'Gharbi', None),
                  ('lina', 'patient', 'Lina', 'Mejri', None)]
        for username, role, fn, ln, spec in people:
            u, created = User.objects.get_or_create(username=username, defaults={
                'role': role, 'first_name': fn, 'last_name': ln, 'email': f'{username}@medlink.test'})
            if created:
                u.set_password(pw)
                u.save()
                if spec:
                    u.doctor_profile.specialty = spec
                    u.doctor_profile.license_number = f'TN-{u.pk:05d}'
                    u.doctor_profile.save()
        sami, lina = User.objects.get(username='sami'), User.objects.get(username='lina')
        if not Consultation.objects.exists():
            Consultation.objects.create(patient=sami, title='Persistent cough', symptoms='Dry cough and mild fever for 3 days.',
                                        duration='3 days', severity='medium')
            Consultation.objects.create(patient=lina, title='Chest pain when climbing stairs', specialty='cardiology',
                                        symptoms='Pressure in the chest after small efforts.', duration='1 week', severity='high')
        self.stdout.write(self.style.SUCCESS('Demo data ready. Logins: admin / dr_amel / dr_karim / sami / lina - password demo12345'))
