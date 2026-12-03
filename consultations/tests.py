from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from .models import Consultation, Message


def make_user(username, role, **kw):
    return User.objects.create_user(username=username, password='pw12345!x', role=role,
                                    email=f'{username}@x.com', first_name=username.title(), last_name='T', **kw)


class MedLinkFlowTests(TestCase):
    def setUp(self):
        self.patient = make_user('sami', User.Role.PATIENT)
        self.other_patient = make_user('lina', User.Role.PATIENT)
        self.doc1 = make_user('amel', User.Role.DOCTOR)
        self.doc2 = make_user('karim', User.Role.DOCTOR)
        self.admin = User.objects.create_superuser('boss', 'boss@x.com', 'pw12345!x')

    def login(self, u):
        self.client.logout()
        self.client.force_login(u)

    def new_consultation(self, severity='medium'):
        self.login(self.patient)
        r = self.client.post(reverse('consultation_create'), {
            'title': 'Bad cough', 'specialty': 'general', 'symptoms': 'Cough and fever',
            'duration': '3 days', 'severity': severity})
        c = Consultation.objects.get()
        self.assertRedirects(r, reverse('consultation_detail', args=[c.pk]))
        return c

    # ---- accounts
    def test_roles_and_profiles(self):
        self.assertTrue(hasattr(self.patient, 'patient_profile'))
        self.assertTrue(hasattr(self.doc1, 'doctor_profile'))
        self.assertEqual(self.admin.role, User.Role.ADMIN)

    def test_signup_flows(self):
        r = self.client.post(reverse('signup_doctor'), {
            'username': 'newdoc', 'first_name': 'N', 'last_name': 'D', 'email': 'nd@x.com', 'phone': '',
            'password1': 'Str0ng!pass99', 'password2': 'Str0ng!pass99',
            'specialty': 'cardiology', 'license_number': 'L1', 'years_experience': 4})
        self.assertRedirects(r, reverse('dashboard'))
        u = User.objects.get(username='newdoc')
        self.assertTrue(u.is_doctor)
        self.assertEqual(u.doctor_profile.specialty, 'cardiology')
        self.client.logout()
        r = self.client.post(reverse('signup_patient'), {
            'username': 'newpat', 'first_name': 'N', 'last_name': 'P', 'email': 'np@x.com', 'phone': '',
            'password1': 'Str0ng!pass99', 'password2': 'Str0ng!pass99', 'gender': 'F'})
        self.assertRedirects(r, reverse('dashboard'))
        self.assertTrue(User.objects.get(username='newpat').is_patient)

    def test_profile_edit(self):
        self.login(self.patient)
        r = self.client.post(reverse('profile'), {
            'first_name': 'Sami', 'last_name': 'B', 'email': 'sami@x.com', 'phone': '123', 'city': 'Tunis',
            'p-blood_type': 'O+', 'p-allergies': 'Penicillin', 'p-chronic_conditions': '', 'p-emergency_contact': 'Mom'})
        self.assertRedirects(r, reverse('profile'))
        self.patient.refresh_from_db()
        self.assertEqual(self.patient.city, 'Tunis')
        self.assertEqual(self.patient.patient_profile.allergies, 'Penicillin')

    # ---- main flow
    def test_full_consultation_flow(self):
        c = self.new_consultation(severity='high')
        self.assertEqual(c.status, 'pending')

        # doctor sees it in the pool and can open it (no medical file before accepting)
        self.login(self.doc1)
        self.assertContains(self.client.get(reverse('pool')), 'Bad cough')
        r = self.client.get(reverse('consultation_detail', args=[c.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertNotContains(r, "Patient's medical file")

        # accept; second doctor loses the race
        self.client.post(reverse('accept', args=[c.pk]))
        self.login(self.doc2)
        self.client.post(reverse('accept', args=[c.pk]))
        c.refresh_from_db()
        self.assertEqual((c.status, c.doctor), ('accepted', self.doc1))
        self.assertEqual(self.client.get(reverse('consultation_detail', args=[c.pk])).status_code, 403)

        # doctor answers and refers patient to a real consultation
        self.login(self.doc1)
        self.assertContains(self.client.get(reverse('consultation_detail', args=[c.pk])), "Patient's medical file")
        self.client.post(reverse('respond', args=[c.pk]), {'response': 'Possible pneumonia, see a doctor.',
                                                           'recommendation': 'in_person'})
        c.refresh_from_db()
        self.assertEqual((c.status, c.recommendation), ('answered', 'in_person'))
        self.assertIsNotNone(c.answered_at)

        # patient sees the answer + alert on dashboard
        self.login(self.patient)
        r = self.client.get(reverse('consultation_detail', args=[c.pk]))
        self.assertContains(r, 'Possible pneumonia')
        self.assertContains(r, 'Book an in-person consultation')
        self.assertContains(self.client.get(reverse('dashboard')), 'Book an in-person consultation')

        # follow-up chat both ways
        self.client.post(reverse('post_message', args=[c.pk]), {'body': 'Thanks, is it urgent?'})
        self.login(self.doc1)
        self.client.post(reverse('post_message', args=[c.pk]), {'body': 'Within 24h please.'})
        self.assertEqual(Message.objects.filter(consultation=c).count(), 2)

        # close
        self.login(self.patient)
        self.client.post(reverse('close', args=[c.pk]))
        c.refresh_from_db()
        self.assertEqual(c.status, 'closed')
        self.client.post(reverse('post_message', args=[c.pk]), {'body': 'late'})
        self.assertEqual(Message.objects.filter(consultation=c).count(), 2)

    def test_privacy(self):
        c = self.new_consultation()
        self.login(self.other_patient)
        self.assertEqual(self.client.get(reverse('consultation_detail', args=[c.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse('post_message', args=[c.pk]), {'body': 'x'}).status_code, 403)
        self.assertEqual(self.client.get(reverse('pool')).status_code, 403)
        self.assertEqual(self.client.get(reverse('user_list')).status_code, 403)
        self.login(self.doc1)
        self.assertEqual(self.client.get(reverse('user_list')).status_code, 403)
        self.assertEqual(self.client.get(reverse('consultation_create')).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(reverse('dashboard')).status_code, 302)

    def test_admin_is_read_only(self):
        c = self.new_consultation()
        self.login(self.admin)
        for name in ('dashboard', 'consultation_list', 'user_list'):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)
        self.assertEqual(self.client.get(reverse('user_detail', args=[self.doc1.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse('user_detail', args=[self.patient.pk])).status_code, 200)
        r = self.client.get(reverse('consultation_detail', args=[c.pk]))
        self.assertContains(r, 'Read-only view')
        self.assertNotContains(r, 'Accept consultation')
        self.assertEqual(self.client.post(reverse('accept', args=[c.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse('respond', args=[c.pk]), {}).status_code, 403)
        self.assertEqual(self.client.post(reverse('post_message', args=[c.pk]), {'body': 'x'}).status_code, 403)

    def test_dashboards_and_lists_render(self):
        c = self.new_consultation()
        self.client.post(reverse('accept', args=[c.pk]))  # patient: should be refused
        c.refresh_from_db(); self.assertEqual(c.status, 'pending')
        for u in (self.patient, self.doc1, self.admin):
            self.login(u)
            self.assertEqual(self.client.get(reverse('dashboard')).status_code, 200)
            self.assertEqual(self.client.get(reverse('consultation_list') + '?status=pending&q=cough').status_code, 200)
            self.assertEqual(self.client.get(reverse('profile')).status_code, 200)
        self.login(self.doc1)
        self.assertEqual(self.client.get(reverse('pool') + '?specialty=general').status_code, 200)
        self.client.post(reverse('accept', args=[c.pk]))
        self.assertContains(self.client.get(reverse('dashboard')), 'Waiting for your answer')
        self.login(self.admin)
        r = self.client.get(reverse('dashboard'))
        self.assertEqual(r.context['total'], 1)
