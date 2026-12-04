from django.urls import path

from . import views

app_name = 'participant'

urlpatterns = [
    path('participants/', views.participant_list, name='list'),
    path('participants/new/', views.participant_create, name='create'),
    path('participants/<int:pk>/', views.participant_detail, name='detail'),
    path('participants/<int:pk>/edit/', views.participant_update, name='update'),
    path('participants/<int:participant_pk>/goals/new/', views.goal_create, name='goal_create'),
    path('participants/<int:participant_pk>/interventions/new/', views.intervention_create, name='intervention_create'),
    path('participants/<int:participant_pk>/progress/new/', views.progress_create, name='progress_create'),
    path('participants/<int:participant_pk>/knowledge/new/', views.participant_knowledge_create, name='participant_knowledge_create'),
    path('activities/<int:pk>/participants/', views.activity_participants, name='activity_participants'),
    path('activities/<int:pk>/attendance/', views.activity_attendance, name='activity_attendance'),
    path('activities/<int:pk>/knowledge/', views.activity_knowledge, name='activity_knowledge'),
]
