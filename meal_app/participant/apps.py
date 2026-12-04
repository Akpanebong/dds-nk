from django.apps import AppConfig


class ParticipantConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'meal_app.participant'
    label = 'participant'
    verbose_name = 'MEAL Participants and Attendance'
