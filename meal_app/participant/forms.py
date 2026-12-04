from django import forms
from django.db.models import Q

from meal_app.meal.models import Indicator

from .models import (ActivityParticipant, Attendance, CropIntervention, KnowledgeAssessment,
                     Participant, ParticipantGoal, ProgressTracker)


class BootstrapFormMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            existing = field.widget.attrs.get('class', '')
            control = 'form-select' if isinstance(field.widget, (forms.Select, forms.SelectMultiple)) else 'form-control'
            field.widget.attrs['class'] = f'{existing} {control}'.strip()
            field.widget.attrs.setdefault('autocomplete', 'off')


class ParticipantForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Participant
        fields = ['participant_code', 'first_name', 'last_name', 'sex', 'date_of_birth', 'phone', 'community', 'occupation', 'livelihood_source', 'active', 'disability', 'notes']
        widgets = {'date_of_birth': forms.DateInput(attrs={'type': 'date'}), 'notes': forms.Textarea(attrs={'rows': 3})}


class ParticipantGoalForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = ParticipantGoal
        fields = ['title', 'description', 'target_date', 'status']
        widgets = {'target_date': forms.DateInput(attrs={'type': 'date'}), 'description': forms.Textarea(attrs={'rows': 3})}


class CropInterventionForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = CropIntervention
        fields = ['crop', 'intervention_type', 'description', 'provider', 'start_date', 'end_date', 'status']
        widgets = {'start_date': forms.DateInput(attrs={'type': 'date'}), 'end_date': forms.DateInput(attrs={'type': 'date'}), 'description': forms.Textarea(attrs={'rows': 3})}


class ProgressTrackerForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = ProgressTracker
        fields = ['crop', 'measurement_date', 'starting_point', 'current_status', 'hectares', 'harvest_amount', 'yield_increment', 'unit', 'notes']
        widgets = {'measurement_date': forms.DateInput(attrs={'type': 'date'}), 'starting_point': forms.Textarea(attrs={'rows': 2}), 'notes': forms.Textarea(attrs={'rows': 3})}


class ActivityParticipantForm(BootstrapFormMixin, forms.Form):
    participants = forms.ModelMultipleChoiceField(queryset=Participant.objects.none(), required=False, widget=forms.CheckboxSelectMultiple, label='Linked participants')

    def __init__(self, *args, activity=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.activity = activity
        self.fields['participants'].queryset = Participant.objects.filter(active=True).order_by('first_name', 'last_name', 'participant_code')
        if activity and not self.is_bound:
            self.initial['participants'] = ActivityParticipant.objects.filter(activity=activity, active=True).values_list('participant_id', flat=True)


class AttendanceCaptureForm(BootstrapFormMixin, forms.Form):
    attendance_date = forms.DateField(label='Activity date', widget=forms.DateInput(attrs={'type': 'date'}))
    present_participants = forms.ModelMultipleChoiceField(queryset=Participant.objects.none(), required=False, widget=forms.CheckboxSelectMultiple, label='Participants present')

    def __init__(self, *args, activity=None, **kwargs):
        super().__init__(*args, **kwargs)
        linked_ids = ActivityParticipant.objects.filter(activity=activity, active=True, participant__active=True).values_list('participant_id', flat=True)
        self.fields['present_participants'].queryset = Participant.objects.filter(pk__in=linked_ids).order_by('first_name', 'last_name', 'participant_code')


class KnowledgeAssessmentForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = KnowledgeAssessment
        fields = ['participant', 'assessment_date', 'assessment_type', 'score', 'max_score', 'notes']
        widgets = {
            'assessment_date': forms.DateInput(attrs={'type': 'date'}),
            'score': forms.NumberInput(attrs={'min': '0', 'step': '0.01'}),
            'max_score': forms.NumberInput(attrs={'min': '0.01', 'step': '0.01'}),
            'notes': forms.Textarea(attrs={'rows': 2}),
        }

    def __init__(self, *args, activity=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.activity = activity
        linked_ids = ActivityParticipant.objects.filter(
            activity=activity, active=True, participant__active=True,
        ).values_list('participant_id', flat=True)
        self.fields['participant'].queryset = Participant.objects.filter(
            pk__in=linked_ids,
        ).order_by('first_name', 'last_name', 'participant_code')

    def clean(self):
        cleaned = super().clean()
        activity = self.activity
        participant = cleaned.get('participant')
        assessment_type = cleaned.get('assessment_type')
        assessment_date = cleaned.get('assessment_date')
        score = cleaned.get('score')
        max_score = cleaned.get('max_score')
        if score is not None and max_score is not None and score > max_score:
            self.add_error('score', 'Score cannot be greater than the maximum score.')
        if activity and participant and assessment_type and assessment_date:
            if assessment_type == 'post':
                pre_test = KnowledgeAssessment.objects.filter(
                    activity=activity, participant=participant,
                    assessment_type='pre',
                ).exclude(pk=self.instance.pk).order_by('-assessment_date').first()
                if not pre_test:
                    self.add_error('assessment_type', 'Record the pre-knowledge test before recording the post-activity test.')
                elif assessment_date < pre_test.assessment_date:
                    self.add_error('assessment_date', 'The post-activity test date cannot be earlier than the pre-test date.')
            elif assessment_type == 'pre':
                post_test = KnowledgeAssessment.objects.filter(
                    activity=activity, participant=participant,
                    assessment_type='post',
                ).exclude(pk=self.instance.pk).order_by('assessment_date').first()
                if post_test and assessment_date > post_test.assessment_date:
                    self.add_error('assessment_date', 'The pre-test date cannot be later than the post-activity test date.')
        return cleaned


class ParticipantKnowledgeAssessmentForm(BootstrapFormMixin, forms.ModelForm):
    activity = forms.ModelChoiceField(
        queryset=Indicator.objects.filter(active=True).order_by('code'),
        label='Activity / training',
    )

    class Meta:
        model = KnowledgeAssessment
        fields = ['activity', 'assessment_date', 'assessment_type', 'score', 'max_score', 'notes']
        widgets = {
            'assessment_date': forms.DateInput(attrs={'type': 'date'}),
            'score': forms.NumberInput(attrs={'min': '0', 'step': '0.01'}),
            'max_score': forms.NumberInput(attrs={'min': '0.01', 'step': '0.01'}),
            'notes': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, participant=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.participant = participant

    def clean(self):
        cleaned = super().clean()
        activity = cleaned.get('activity')
        assessment_type = cleaned.get('assessment_type')
        assessment_date = cleaned.get('assessment_date')
        score = cleaned.get('score')
        max_score = cleaned.get('max_score')
        if score is not None and max_score is not None and score > max_score:
            self.add_error('score', 'Score cannot be greater than the maximum score.')
        if activity and self.participant and assessment_type and assessment_date:
            if assessment_type == 'post':
                pre_test = KnowledgeAssessment.objects.filter(
                    activity=activity, participant=self.participant,
                    assessment_type='pre',
                ).exclude(pk=self.instance.pk).order_by('-assessment_date').first()
                if not pre_test:
                    self.add_error('assessment_type', 'Record the pre-knowledge test before recording the post-activity test.')
                elif assessment_date < pre_test.assessment_date:
                    self.add_error('assessment_date', 'The post-activity test date cannot be earlier than the pre-test date.')
            elif assessment_type == 'pre':
                post_test = KnowledgeAssessment.objects.filter(
                    activity=activity, participant=self.participant,
                    assessment_type='post',
                ).exclude(pk=self.instance.pk).order_by('assessment_date').first()
                if post_test and assessment_date > post_test.assessment_date:
                    self.add_error('assessment_date', 'The pre-test date cannot be later than the post-activity test date.')
        return cleaned
