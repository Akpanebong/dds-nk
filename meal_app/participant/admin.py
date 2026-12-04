from django.contrib import admin

from .models import (ActivityParticipant, Attendance, CropIntervention, KnowledgeAssessment,
                     Participant, ParticipantGoal, ProgressTracker)


@admin.register(Participant)
class ParticipantAdmin(admin.ModelAdmin):
    list_display = ('participant_code', 'first_name', 'last_name', 'occupation', 'community', 'active')
    list_filter = ('active', 'sex', 'community')
    search_fields = ('participant_code', 'first_name', 'last_name', 'phone', 'community', 'occupation')


@admin.register(ParticipantGoal)
class ParticipantGoalAdmin(admin.ModelAdmin):
    list_display = ('participant', 'title', 'status', 'target_date')
    list_filter = ('status', 'target_date')
    search_fields = ('participant__participant_code', 'participant__first_name', 'participant__last_name', 'title')


@admin.register(CropIntervention)
class CropInterventionAdmin(admin.ModelAdmin):
    list_display = ('participant', 'crop', 'intervention_type', 'status', 'start_date')
    list_filter = ('crop', 'status', 'start_date')
    search_fields = ('participant__participant_code', 'participant__first_name', 'participant__last_name', 'intervention_type', 'provider')


@admin.register(ProgressTracker)
class ProgressTrackerAdmin(admin.ModelAdmin):
    list_display = ('participant', 'crop', 'measurement_date', 'current_status', 'hectares', 'harvest_amount', 'yield_increment')
    list_filter = ('crop', 'current_status', 'measurement_date')
    search_fields = ('participant__participant_code', 'participant__first_name', 'participant__last_name', 'starting_point')


@admin.register(ActivityParticipant)
class ActivityParticipantAdmin(admin.ModelAdmin):
    list_display = ('activity', 'participant', 'active', 'enrolled_at')
    list_filter = ('active', 'activity__output')
    search_fields = ('activity__code', 'activity__title', 'participant__participant_code', 'participant__first_name', 'participant__last_name')


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ('activity', 'participant', 'attendance_date', 'present', 'marked_by')
    list_filter = ('present', 'attendance_date', 'activity__output')
    search_fields = ('activity__code', 'participant__participant_code', 'participant__first_name', 'participant__last_name')


@admin.register(KnowledgeAssessment)
class KnowledgeAssessmentAdmin(admin.ModelAdmin):
    list_display = ('activity', 'participant', 'assessment_date', 'assessment_type', 'score', 'max_score', 'percentage', 'assessed_by')
    list_filter = ('assessment_type', 'assessment_date', 'activity__output')
    search_fields = ('activity__code', 'participant__participant_code', 'participant__first_name', 'participant__last_name')
