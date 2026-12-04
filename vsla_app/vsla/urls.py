from django.urls import path
from . import views

app_name = "vsla"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("groups/", views.group_list, name="groups"),
    path("groups/new/", views.group_create, name="group_create"),
    path("groups/<slug:slug>/", views.group_detail, name="group_detail"),
    path("members/", views.member_list, name="members"),
    path("members/new/", views.member_create, name="member_create"),
    path("members/<slug:member_no>/edit/", views.member_edit, name="member_edit"),
    path("members/<slug:member_no>/goals/new/", views.member_goal_create, name="member_goal_create"),
    path("members/<slug:member_no>/goals/<int:goal_id>/edit/", views.member_goal_edit, name="member_goal_edit"),
    path("members/<slug:member_no>/", views.member_detail, name="member_detail"),
    path("savings/", views.savings_list, name="savings"),
    path("savings/new/", views.savings_create, name="savings_create"),
    path("loans/", views.loan_list, name="loans"),
    path("loans/new/", views.loan_create, name="loan_create"),
    path("loans/<slug:loan_no>/", views.loan_detail, name="loan_detail"),
    path("loans/<slug:loan_no>/repay/", views.repayment_create, name="repayment_create"),
    path("meetings/", views.meeting_list, name="meetings"),
    path("meetings/new/", views.meeting_create, name="meeting_create"),
    path("meetings/<int:meeting_id>/minutes/download/", views.meeting_minutes_download, name="meeting_minutes_download"),
    path("activities/", views.activity_list, name="activity_list"),
    path("activities/new/", views.activity_create, name="activity_create"),
    path("social-fund/", views.social_fund_list, name="social_fund"),
    path("social-fund/new/", views.social_fund_create, name="social_fund_create"),
]
