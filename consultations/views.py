from datetime import timedelta

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Avg, Count, ExpressionWrapper, F, DurationField, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.decorators import role_required
from accounts.models import SPECIALTIES, User

from .forms import ConsultationForm, MessageForm, ResponseForm
from .models import Consultation, Message

PATIENT, DOCTOR, ADMIN = User.Role.PATIENT, User.Role.DOCTOR, User.Role.ADMIN
S = Consultation.Status


def _paginate(request, qs, per_page=12):
    return Paginator(qs, per_page).get_page(request.GET.get('page'))


def _urgent_first(qs):
    """Severe cases first, then oldest first (they have waited longest)."""
    from django.db.models import Case, IntegerField, Value, When
    rank = Case(When(severity='high', then=Value(0)), When(severity='medium', then=Value(1)),
                default=Value(2), output_field=IntegerField())
    return qs.annotate(_rank=rank).order_by('_rank', 'created_at')


# --------------------------------------------------------------------- dashboards
@role_required(PATIENT, DOCTOR, ADMIN)
def dashboard(request):
    user = request.user
    if user.is_patient:
        return _patient_dashboard(request)
    if user.is_doctor:
        return _doctor_dashboard(request)
    return _admin_dashboard(request)


def _patient_dashboard(request):
    qs = Consultation.objects.filter(patient=request.user).select_related('doctor')
    ctx = {
        'total': qs.count(),
        'waiting': qs.filter(status=S.PENDING).count(),
        'in_progress': qs.filter(status=S.ACCEPTED).count(),
        'answered': qs.filter(status=S.ANSWERED).count(),
        'alerts': qs.filter(recommendation__in=[Consultation.Recommendation.IN_PERSON,
                                                Consultation.Recommendation.EMERGENCY],
                            status__in=[S.ANSWERED, S.ACCEPTED]),
        'recent': qs[:6],
    }
    return render(request, 'dashboards/patient.html', ctx)


def _doctor_dashboard(request):
    me = request.user
    mine = Consultation.objects.filter(doctor=me).select_related('patient')
    pending = Consultation.objects.filter(status=S.PENDING)
    ctx = {
        'pending_count': pending.count(),
        'pending_my_specialty': pending.filter(specialty=getattr(me.doctor_profile, 'specialty', '')).count()
        if hasattr(me, 'doctor_profile') else 0,
        'to_answer': mine.filter(status=S.ACCEPTED).count(),
        'answered_count': mine.filter(status__in=[S.ANSWERED, S.CLOSED]).count(),
        'in_person_count': mine.filter(recommendation__in=['in_person', 'emergency']).count(),
        'urgent': _urgent_first(pending.select_related('patient'))[:5],
        'active': mine.filter(status=S.ACCEPTED).order_by('accepted_at')[:6],
        'recent_done': mine.filter(status__in=[S.ANSWERED, S.CLOSED]).order_by('-answered_at')[:5],
    }
    return render(request, 'dashboards/doctor.html', ctx)


def _admin_dashboard(request):
    now = timezone.now()
    week_ago = now - timedelta(days=7)
    all_c = Consultation.objects.all()
    by_status = {row['status']: row['n'] for row in all_c.values('status').annotate(n=Count('id'))}
    wait = all_c.exclude(accepted_at=None).aggregate(
        avg=Avg(ExpressionWrapper(F('accepted_at') - F('created_at'), output_field=DurationField())))['avg']
    answered = all_c.exclude(answered_at=None).count()
    referred = all_c.filter(recommendation__in=['in_person', 'emergency']).count()
    ctx = {
        'patients': User.objects.filter(role=PATIENT).count(),
        'doctors': User.objects.filter(role=DOCTOR).count(),
        'total': all_c.count(),
        'week': all_c.filter(created_at__gte=week_ago).count(),
        'statuses': [(label, by_status.get(value, 0)) for value, label in S.choices],
        'pending_urgent': all_c.filter(status=S.PENDING, severity='high').count(),
        'avg_wait_minutes': round(wait.total_seconds() / 60) if wait else None,
        'referred': referred,
        'referred_pct': round(100 * referred / answered) if answered else 0,
        'recent': all_c.select_related('patient', 'doctor')[:8],
        'doctor_stats': User.objects.filter(role=DOCTOR).annotate(
            handled=Count('handled_consultations'),
            answered=Count('handled_consultations', filter=Q(handled_consultations__answered_at__isnull=False)),
        ).order_by('-handled')[:8],
    }
    return render(request, 'dashboards/admin.html', ctx)


# --------------------------------------------------------------------- patient actions
@role_required(PATIENT)
def consultation_create(request):
    form = ConsultationForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        c = form.save(commit=False)
        c.patient = request.user
        c.save()
        messages.success(request, 'Your request was sent. A doctor will respond soon.')
        return redirect('consultation_detail', pk=c.pk)
    return render(request, 'consultations/form.html', {'form': form})


# --------------------------------------------------------------------- lists
@role_required(PATIENT, DOCTOR, ADMIN)
def consultation_list(request):
    """Patient: my requests. Doctor: consultations I took. Admin: everything (read-only)."""
    user = request.user
    qs = Consultation.objects.select_related('patient', 'doctor')
    if user.is_patient:
        qs, heading = qs.filter(patient=user), 'My consultations'
    elif user.is_doctor:
        qs, heading = qs.filter(doctor=user), 'My patients\' consultations'
    else:
        heading = 'All consultations'

    status = request.GET.get('status', '')
    if status in S.values:
        qs = qs.filter(status=status)
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(symptoms__icontains=q) |
                       Q(patient__username__icontains=q) | Q(patient__last_name__icontains=q))
    return render(request, 'consultations/list.html', {
        'page': _paginate(request, qs), 'heading': heading, 'status': status, 'q': q,
        'statuses': S.choices,
        'show_patient': not user.is_patient, 'show_doctor': user.is_platform_admin,
    })


@role_required(DOCTOR)
def pool(request):
    """Open requests any doctor can accept."""
    qs = Consultation.objects.filter(status=S.PENDING).select_related('patient')
    specialty = request.GET.get('specialty', '')
    if specialty in dict(SPECIALTIES):
        qs = qs.filter(specialty=specialty)
    return render(request, 'consultations/pool.html', {
        'page': _paginate(request, _urgent_first(qs)), 'specialties': SPECIALTIES, 'specialty': specialty,
    })


# --------------------------------------------------------------------- detail
def _can_view(user, c):
    if user.is_platform_admin:
        return True
    if user.is_patient:
        return c.patient_id == user.id
    if user.is_doctor:
        return c.doctor_id == user.id or c.status == S.PENDING
    return False


@role_required(PATIENT, DOCTOR, ADMIN)
def consultation_detail(request, pk):
    c = get_object_or_404(Consultation.objects.select_related('patient', 'doctor'), pk=pk)
    user = request.user
    if not _can_view(user, c):
        raise PermissionDenied

    is_assigned_doctor = user.is_doctor and c.doctor_id == user.id
    can_accept = user.is_doctor and c.status == S.PENDING
    can_respond = is_assigned_doctor and c.status in (S.ACCEPTED, S.ANSWERED)
    can_chat = c.chat_enabled and (is_assigned_doctor or (user.is_patient and c.patient_id == user.id))
    can_close = c.status != S.CLOSED and (is_assigned_doctor or (user.is_patient and c.patient_id == user.id)) \
        and c.status == S.ANSWERED

    # a doctor sees the patient's medical file only once the consultation is theirs
    patient_file = None
    if user.is_platform_admin or is_assigned_doctor or user.is_patient:
        patient_file = getattr(c.patient, 'patient_profile', None)

    return render(request, 'consultations/detail.html', {
        'c': c, 'messages_list': c.messages.select_related('sender'),
        'can_accept': can_accept, 'can_respond': can_respond, 'can_chat': can_chat,
        'can_close': can_close, 'patient_file': patient_file,
        'response_form': ResponseForm(instance=c) if can_respond else None,
        'message_form': MessageForm() if can_chat else None,
        'readonly_admin': user.is_platform_admin,
    })


# --------------------------------------------------------------------- doctor actions
@role_required(DOCTOR)
@require_POST
def accept(request, pk):
    # single atomic UPDATE: if two doctors click at once, only one row is changed
    updated = Consultation.objects.filter(pk=pk, status=S.PENDING).update(
        doctor=request.user, status=S.ACCEPTED, accepted_at=timezone.now())
    if updated:
        messages.success(request, 'You accepted this consultation. Please write your answer below.')
    else:
        messages.warning(request, 'Sorry, this consultation was already taken by another doctor.')
    return redirect('consultation_detail', pk=pk)


@role_required(DOCTOR)
@require_POST
def respond(request, pk):
    c = get_object_or_404(Consultation, pk=pk, doctor=request.user, status__in=[S.ACCEPTED, S.ANSWERED])
    form = ResponseForm(request.POST, instance=c)
    if form.is_valid():
        c = form.save(commit=False)
        c.status = S.ANSWERED
        c.answered_at = timezone.now()
        c.save()
        messages.success(request, 'Your answer was sent to the patient.')
    else:
        messages.error(request, 'Please write an answer and choose a recommendation.')
    return redirect('consultation_detail', pk=pk)


# --------------------------------------------------------------------- shared actions
@role_required(PATIENT, DOCTOR)
@require_POST
def post_message(request, pk):
    c = get_object_or_404(Consultation, pk=pk)
    user = request.user
    allowed = (user.is_doctor and c.doctor_id == user.id) or (user.is_patient and c.patient_id == user.id)
    if not allowed:
        raise PermissionDenied
    if not c.chat_enabled:
        messages.error(request, 'This conversation is not open for messages.')
    else:
        form = MessageForm(request.POST)
        if form.is_valid():
            Message.objects.create(consultation=c, sender=user, body=form.cleaned_data['body'])
    return redirect('consultation_detail', pk=pk)


@role_required(PATIENT, DOCTOR)
@require_POST
def close(request, pk):
    c = get_object_or_404(Consultation, pk=pk, status=S.ANSWERED)
    user = request.user
    if not ((user.is_doctor and c.doctor_id == user.id) or (user.is_patient and c.patient_id == user.id)):
        raise PermissionDenied
    c.status, c.closed_at = S.CLOSED, timezone.now()
    c.save(update_fields=['status', 'closed_at'])
    messages.success(request, 'Consultation closed.')
    return redirect('consultation_detail', pk=pk)


# --------------------------------------------------------------------- admin (read-only)
@role_required(ADMIN)
def user_list(request):
    qs = User.objects.exclude(role=ADMIN).select_related('doctor_profile').annotate(
        n_requests=Count('consultations', distinct=True),
        n_handled=Count('handled_consultations', distinct=True))
    role = request.GET.get('role', '')
    if role in (PATIENT, DOCTOR):
        qs = qs.filter(role=role)
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(Q(username__icontains=q) | Q(first_name__icontains=q) |
                       Q(last_name__icontains=q) | Q(email__icontains=q))
    return render(request, 'accounts/user_list.html', {
        'page': _paginate(request, qs.order_by('-date_joined')), 'role': role, 'q': q})


@role_required(ADMIN)
def user_detail(request, pk):
    u = get_object_or_404(User.objects.exclude(role=ADMIN), pk=pk)
    qs = Consultation.objects.filter(Q(patient=u) | Q(doctor=u)).select_related('patient', 'doctor')
    return render(request, 'accounts/user_detail.html', {'u': u, 'consultations': qs[:20]})
