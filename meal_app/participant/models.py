from django.conf import settings
from django.db import models
from django.utils import timezone

from core.models import AuditStampedModel


class Participant(AuditStampedModel):
    SEX_CHOICES = (
        ('female', 'Female'),
        ('male', 'Male'),
        ('other', 'Other / prefer not to say'),
    )

    participant_code = models.CharField(max_length=50, unique=True, db_index=True)
    first_name = models.CharField(max_length=120)
    last_name = models.CharField(max_length=120, blank=True)
    sex = models.CharField(max_length=20, choices=SEX_CHOICES, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    phone = models.CharField(max_length=40, blank=True)
    community = models.CharField(max_length=160, blank=True)
    occupation = models.CharField(max_length=160, blank=True)
    livelihood_source = models.CharField(max_length=250, blank=True)
    active = models.BooleanField(default=True, db_index=True)
    disability = models.BooleanField(default=False)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ['first_name', 'last_name', 'participant_code']
        indexes = [models.Index(fields=['active', 'last_name'], name='part_active_name_idx')]

    @property
    def full_name(self):
        return ' '.join(part for part in (self.first_name, self.last_name) if part).strip()

    def __str__(self):
        return f'{self.participant_code} - {self.full_name}'


class ParticipantGoal(AuditStampedModel):
    STATUS_CHOICES = (
        ('planned', 'Planned'),
        ('in_progress', 'In progress'),
        ('achieved', 'Achieved'),
        ('paused', 'Paused'),
    )

    participant = models.ForeignKey(Participant, related_name='goals', on_delete=models.CASCADE)
    title = models.CharField(max_length=250)
    description = models.TextField(blank=True)
    target_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='planned')

    class Meta:
        ordering = ['status', 'target_date', 'title']

    def __str__(self):
        return f'{self.participant.participant_code}: {self.title}'


class CropIntervention(AuditStampedModel):
    CROP_CHOICES = (
        ('maize', 'Maize'),
        ('sorghum', 'Sorghum'),
        ('beans', 'Beans'),
        ('groundnuts', 'Groundnuts'),
        ('vegetables', 'Vegetables'),
        ('other', 'Other'),
    )
    STATUS_CHOICES = (
        ('planned', 'Planned'),
        ('ongoing', 'Ongoing'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
    )

    participant = models.ForeignKey(Participant, related_name='interventions', on_delete=models.CASCADE)
    crop = models.CharField(max_length=30, choices=CROP_CHOICES)
    intervention_type = models.CharField(max_length=180, help_text='For example: seed, training, demo plot, irrigation, or input support.')
    description = models.TextField(blank=True)
    provider = models.CharField(max_length=180, blank=True)
    start_date = models.DateField(default=timezone.localdate)
    end_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='planned')

    class Meta:
        ordering = ['-start_date', 'crop']

    def __str__(self):
        return f'{self.participant.participant_code}: {self.get_crop_display()} - {self.intervention_type}'


class ProgressTracker(AuditStampedModel):
    STATUS_CHOICES = (
        ('baseline', 'Baseline'),
        ('in_progress', 'In progress'),
        ('improved', 'Improved'),
        ('completed', 'Completed'),
        ('needs_support', 'Needs support'),
    )

    participant = models.ForeignKey(Participant, related_name='progress_records', on_delete=models.CASCADE)
    crop = models.CharField(max_length=30, choices=CropIntervention.CROP_CHOICES)
    measurement_date = models.DateField(default=timezone.localdate)
    starting_point = models.CharField(max_length=500, help_text='Describe the baseline before the intervention.')
    current_status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='baseline')
    hectares = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True, help_text='Land area under the crop.')
    harvest_amount = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True, help_text='Harvest amount for this measurement period.')
    yield_increment = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True, help_text='Increase in yield compared with the starting point.')
    unit = models.CharField(max_length=50, default='kg', help_text='Unit used for harvest and yield increment.')
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ['-measurement_date', '-created_at']
        indexes = [
            models.Index(fields=['participant', 'crop', 'measurement_date'], name='part_progress_crop_date_idx'),
        ]

    def __str__(self):
        return f'{self.participant.participant_code}: {self.get_crop_display()} / {self.measurement_date}'


class ActivityParticipant(AuditStampedModel):
    activity = models.ForeignKey('meal.Indicator', related_name='participant_links', on_delete=models.CASCADE)
    participant = models.ForeignKey(Participant, related_name='activity_links', on_delete=models.PROTECT)
    active = models.BooleanField(default=True, db_index=True)
    enrolled_at = models.DateField(default=timezone.localdate)

    class Meta:
        ordering = ['participant__first_name', 'participant__last_name']
        constraints = [models.UniqueConstraint(fields=['activity', 'participant'], name='unique_part_activity_participant')]
        indexes = [models.Index(fields=['activity', 'active'], name='part_activity_link_idx')]


class Attendance(AuditStampedModel):
    activity = models.ForeignKey('meal.Indicator', related_name='attendance_records', on_delete=models.CASCADE)
    participant = models.ForeignKey(Participant, related_name='attendance_records', on_delete=models.PROTECT)
    attendance_date = models.DateField(db_index=True)
    present = models.BooleanField(default=False)
    notes = models.CharField(max_length=300, blank=True)
    marked_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='participant_attendance_marked')

    class Meta:
        ordering = ['-attendance_date', 'participant__first_name', 'participant__last_name']
        constraints = [models.UniqueConstraint(fields=['activity', 'participant', 'attendance_date'], name='unique_part_attendance_entry')]
        indexes = [models.Index(fields=['activity', 'attendance_date'], name='part_att_date_idx')]


class KnowledgeAssessment(AuditStampedModel):
    TEST_CHOICES = (
        ('pre', 'Pre-knowledge test'),
        ('post', 'Post-activity test'),
    )

    activity = models.ForeignKey('meal.Indicator', related_name='knowledge_assessments', on_delete=models.CASCADE)
    participant = models.ForeignKey(Participant, related_name='knowledge_assessments', on_delete=models.PROTECT)
    assessment_date = models.DateField(default=timezone.localdate, db_index=True)
    assessment_type = models.CharField(max_length=10, choices=TEST_CHOICES)
    score = models.DecimalField(max_digits=8, decimal_places=2)
    max_score = models.DecimalField(max_digits=8, decimal_places=2, default=100)
    notes = models.TextField(blank=True)
    assessed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='participant_knowledge_assessed')

    class Meta:
        ordering = ['-assessment_date', 'participant__first_name', 'participant__last_name']
        constraints = [models.UniqueConstraint(fields=['activity', 'participant', 'assessment_date', 'assessment_type'], name='unique_part_knowledge_test')]
        indexes = [models.Index(fields=['activity', 'assessment_date', 'assessment_type'], name='part_knowledge_idx')]

    @property
    def percentage(self):
        if not self.max_score:
            return 0
        return round((self.score / self.max_score) * 100, 2)

    def __str__(self):
        return f'{self.participant.participant_code}: {self.get_assessment_type_display()} / {self.assessment_date}'
