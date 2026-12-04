from datetime import datetime

from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from core.access import access_required, crud_access_required
from core.utils import audit, stamp_audit as _stamp_audit
from meal_app.meal.models import Indicator

from .forms import (ActivityParticipantForm, AttendanceCaptureForm, CropInterventionForm,
                    KnowledgeAssessmentForm, ParticipantForm, ParticipantGoalForm,
                    ParticipantKnowledgeAssessmentForm, ProgressTrackerForm)
from .models import (ActivityParticipant, Attendance, CropIntervention, KnowledgeAssessment,
                     Participant, ParticipantGoal, ProgressTracker)


@access_required('meal')
def participant_list(request):
    query = request.GET.get('q', '').strip()
    participants = Participant.objects.filter(active=True)
    if query:
        participants = participants.filter(
            Q(participant_code__icontains=query) | Q(first_name__icontains=query)
            | Q(last_name__icontains=query) | Q(phone__icontains=query)
            | Q(community__icontains=query) | Q(occupation__icontains=query)
        )
    participants = participants.order_by('first_name', 'last_name', 'participant_code')
    paginator = Paginator(participants, 20)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(request, 'participant/participants.html', {
        'participants': page_obj, 'page_obj': page_obj, 'participant_count': paginator.count,
        'q': query, 'current_year': timezone.localdate().year,
    })


@access_required('meal')
def participant_detail(request, pk):
    participant = get_object_or_404(Participant, pk=pk)
    goals = participant.goals.all()
    interventions = participant.interventions.all()
    progress_records = participant.progress_records.all()
    knowledge_assessments = participant.knowledge_assessments.select_related('activity').all()
    return render(request, 'participant/participant_detail.html', {
        'participant': participant,
        'goals': goals,
        'interventions': interventions,
        'progress_records': progress_records,
        'attendance_count': participant.attendance_records.filter(present=True).count(),
        'knowledge_count': participant.knowledge_assessments.count(),
        'knowledge_assessments': knowledge_assessments,
        'total_records': goals.count() + interventions.count() + progress_records.count() + knowledge_assessments.count(),
    })


@crud_access_required('meal')
def participant_create(request):
    form = ParticipantForm(request.POST or None)
    if form.is_valid():
        participant = _stamp_audit(form.save(commit=False), request.user, creating=True)
        participant.save()
        audit(request, 'Created MEAL participant', 'MEAL', participant)
        messages.success(request, 'Participant added to the register.')
        return redirect('participant:detail', pk=participant.pk)
    return render(request, 'participant/form.html', {'form': form, 'title': 'Create participant', 'cancel_url': 'participant:list'})


@crud_access_required('meal')
def participant_update(request, pk):
    participant = get_object_or_404(Participant, pk=pk)
    form = ParticipantForm(request.POST or None, instance=participant)
    if form.is_valid():
        participant = _stamp_audit(form.save(commit=False), request.user)
        participant.save()
        audit(request, 'Updated MEAL participant', 'MEAL', participant)
        messages.success(request, 'Participant details updated.')
        return redirect('participant:detail', pk=participant.pk)
    return render(request, 'participant/form.html', {'form': form, 'title': f'Edit {participant.full_name}', 'cancel_url': 'participant:detail', 'cancel_args': [participant.pk]})


def _participant_child_form(request, participant, form_class, title, related_name):
    instance = None
    form = form_class(request.POST or None, instance=instance)
    if form.is_valid():
        record = form.save(commit=False)
        setattr(record, 'participant', participant)
        record = _stamp_audit(record, request.user, creating=True)
        record.save()
        messages.success(request, f'{title} saved.')
        return redirect('participant:detail', pk=participant.pk)
    return render(request, 'participant/form.html', {'form': form, 'title': title, 'cancel_url': 'participant:detail', 'cancel_args': [participant.pk]})


@crud_access_required('meal')
def goal_create(request, participant_pk):
    return _participant_child_form(request, get_object_or_404(Participant, pk=participant_pk), ParticipantGoalForm, 'Add participant goal', 'goals')


@crud_access_required('meal')
def intervention_create(request, participant_pk):
    return _participant_child_form(request, get_object_or_404(Participant, pk=participant_pk), CropInterventionForm, 'Add crop intervention', 'interventions')


@crud_access_required('meal')
def progress_create(request, participant_pk):
    return _participant_child_form(request, get_object_or_404(Participant, pk=participant_pk), ProgressTrackerForm, 'Add progress measurement', 'progress_records')


@crud_access_required('meal')
def participant_knowledge_create(request, participant_pk):
    participant = get_object_or_404(Participant, pk=participant_pk)
    instance = None
    if request.method == 'POST':
        activity_id = request.POST.get('activity')
        assessment_date = request.POST.get('assessment_date')
        assessment_type = request.POST.get('assessment_type')
        if activity_id and assessment_date and assessment_type:
            instance = KnowledgeAssessment.objects.filter(
                participant=participant, activity_id=activity_id,
                assessment_date=assessment_date, assessment_type=assessment_type,
            ).first()
    form = ParticipantKnowledgeAssessmentForm(request.POST or None, instance=instance, participant=participant)
    if form.is_valid():
        assessment = form.save(commit=False)
        assessment.participant = participant
        assessment.assessed_by = request.user
        assessment = _stamp_audit(assessment, request.user, creating=instance is None)
        assessment.save()
        audit(request, 'Recorded participant knowledge assessment', 'MEAL', assessment)
        messages.success(request, 'Knowledge assessment saved for this participant.')
        return redirect('participant:detail', pk=participant.pk)
    return render(request, 'participant/form.html', {
        'form': form,
        'title': f'Knowledge test — {participant.full_name}',
        'subtitle': 'The participant is already selected. Choose the training activity and record the pre- or post-activity score.',
        'cancel_url': 'participant:detail',
        'cancel_args': [participant.pk],
    })


@crud_access_required('meal')
def activity_participants(request, pk):
    activity = get_object_or_404(Indicator, pk=pk, active=True)
    form = ActivityParticipantForm(request.POST or None, activity=activity)
    if form.is_valid():
        selected = set(form.cleaned_data['participants'].values_list('pk', flat=True))
        ActivityParticipant.objects.filter(activity=activity).update(active=False)
        for participant_id in selected:
            ActivityParticipant.objects.update_or_create(
                activity=activity, participant_id=participant_id,
                defaults={'active': True, 'updated_by': request.user},
            )
        audit(request, 'Updated MEAL activity participant links', 'MEAL', activity, f'{len(selected)} participants linked')
        messages.success(request, f'{len(selected)} participant(s) linked to {activity.code}.')
        return redirect('participant:activity_participants', pk=activity.pk)
    linked_count = ActivityParticipant.objects.filter(activity=activity, active=True, participant__active=True).count()
    return render(request, 'participant/activity_participants.html', {'activity': activity, 'form': form, 'linked_count': linked_count})


@crud_access_required('meal')
def activity_knowledge(request, pk):
    activity = get_object_or_404(Indicator, pk=pk, active=True)
    instance = None
    if request.method == 'POST':
        participant_id = request.POST.get('participant')
        assessment_date = request.POST.get('assessment_date')
        assessment_type = request.POST.get('assessment_type')
        if participant_id and assessment_date and assessment_type:
            instance = KnowledgeAssessment.objects.filter(
                activity=activity, participant_id=participant_id,
                assessment_date=assessment_date, assessment_type=assessment_type,
            ).first()
    form = KnowledgeAssessmentForm(request.POST or None, instance=instance, activity=activity)
    if form.is_valid():
        assessment = form.save(commit=False)
        assessment.activity = activity
        assessment.assessed_by = request.user
        assessment = _stamp_audit(assessment, request.user, creating=instance is None)
        assessment.save()
        audit(request, 'Recorded participant knowledge assessment', 'MEAL', assessment)
        messages.success(request, 'Knowledge assessment saved.')
        return redirect('participant:activity_knowledge', pk=activity.pk)

    assessments = list(KnowledgeAssessment.objects.filter(activity=activity).select_related('participant'))
    summary_map = {}
    for assessment in assessments:
        item = summary_map.setdefault(assessment.participant_id, {'participant': assessment.participant, 'pre': None, 'post': None})
        if assessment.assessment_type == 'pre' and item['pre'] is None:
            item['pre'] = assessment
        elif assessment.assessment_type == 'post' and item['post'] is None:
            item['post'] = assessment
    knowledge_summary = []
    for item in summary_map.values():
        item['change'] = round(item['post'].percentage - item['pre'].percentage, 2) if item['pre'] and item['post'] else None
        knowledge_summary.append(item)
    knowledge_summary.sort(key=lambda item: item['participant'].full_name.lower())
    return render(request, 'participant/activity_knowledge.html', {
        'activity': activity, 'form': form, 'assessments': assessments,
        'knowledge_summary': knowledge_summary,
    })


@access_required('meal')
def activity_attendance(request, pk):
    activity = get_object_or_404(Indicator, pk=pk, active=True)
    try:
        selected_date = datetime.strptime(request.GET.get('date', ''), '%Y-%m-%d').date() if request.GET.get('date') else timezone.localdate()
    except ValueError:
        selected_date = timezone.localdate()
    linked = list(ActivityParticipant.objects.filter(activity=activity, active=True, participant__active=True).select_related('participant'))
    linked_ids = [link.participant_id for link in linked]
    present_ids = set(Attendance.objects.filter(activity=activity, attendance_date=selected_date, present=True, participant_id__in=linked_ids).values_list('participant_id', flat=True))
    form = AttendanceCaptureForm(request.POST or None, activity=activity, initial={'attendance_date': selected_date, 'present_participants': present_ids})
    if form.is_valid():
        attendance_date = form.cleaned_data['attendance_date']
        present_ids = set(form.cleaned_data['present_participants'].values_list('pk', flat=True))
        with transaction.atomic():
            for participant_id in linked_ids:
                Attendance.objects.update_or_create(
                    activity=activity, participant_id=participant_id, attendance_date=attendance_date,
                    defaults={'present': participant_id in present_ids, 'marked_by': request.user, 'updated_by': request.user},
                )
        messages.success(request, f'Attendance saved: {len(present_ids)} present out of {len(linked_ids)} linked participants.')
        return redirect(f'{reverse("participant:activity_attendance", args=[activity.pk])}?date={attendance_date.isoformat()}')
    sessions = list(
        Attendance.objects.filter(activity=activity)
        .values('attendance_date')
        .annotate(
            present_count=Count('id', filter=Q(present=True)),
            recorded_count=Count('id'),
        )
        .order_by('-attendance_date')
    )
    highest_session = max(sessions, key=lambda session: session['present_count'], default=None)
    repeat_attendees = (
        Attendance.objects.filter(activity=activity, present=True)
        .values('participant_id', 'participant__participant_code', 'participant__first_name', 'participant__last_name')
        .annotate(attendance_count=Count('id'))
        .filter(attendance_count__gt=1)
        .order_by('-attendance_count', 'participant__first_name', 'participant__last_name')
    )
    return render(request, 'participant/activity_attendance.html', {
        'activity': activity, 'form': form, 'linked_count': len(linked),
        'present_count': len(present_ids), 'selected_date': selected_date,
        'sessions': sessions, 'highest_session': highest_session,
        'repeat_attendees': repeat_attendees,
    })
