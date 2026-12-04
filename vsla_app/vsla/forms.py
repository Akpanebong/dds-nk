from decimal import Decimal

from django import forms
from django.utils import timezone
from .models import VSLAGroup, VSLAMember, VSLAMemberGoal, SavingsTransaction, Loan, LoanRepayment, VSLA_Meeting, GroupActivity, SocialFundTransaction, MeetingAttendance


class StyledModelForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs.setdefault("class", "form-check-input")
            elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
                widget.attrs.setdefault("class", "form-select")
            else:
                widget.attrs.setdefault("class", "form-control")
            if isinstance(widget, forms.Textarea):
                widget.attrs.setdefault("rows", 1)


class MemberSelect(forms.Select):
    """Select widget carrying each member's group for client-side syncing."""
    def create_option(self, name, value, label, selected, index, subindex=None, attrs=None):
        option = super().create_option(name, value, label, selected, index, subindex, attrs)
        if value and hasattr(self, "member_groups"):
            group_id = self.member_groups.get(str(value))
            if group_id:
                option["attrs"]["data-group-id"] = str(group_id)
        return option


class VSLAGroupForm(StyledModelForm):
    class Meta:
        model = VSLAGroup
        fields = ["name", "project_name", "donor_name", "district", "sub_county", "parish_or_village", "meeting_day", "meeting_location", "weekly_share_value", "max_shares_per_week", "loan_interest_rate", "loan_duration_weeks", "start_date", "cycle_end_date", "status", "notes"]
        widgets = {"notes": forms.Textarea(attrs={"rows": 3})}


class VSLAMemberForm(StyledModelForm):
    class Meta:
        model = VSLAMember
        fields = ["group", "first_name", "last_name", "gender", "date_of_birth", "phone", "national_id", "household_id", "village", "disability_inclusion", "refugee_or_host_community", "joined_on", "status", "position", "position_other", "next_of_kin", "next_of_kin_phone", "consent_for_data", "notes"]
        widgets = {"date_of_birth": forms.DateInput(attrs={"type": "date"}), "joined_on": forms.DateInput(attrs={"type": "date"}), "notes": forms.Textarea(attrs={"rows": 3})}


class VSLAMemberGoalForm(StyledModelForm):
    class Meta:
        model = VSLAMemberGoal
        fields = ["name", "target_amount", "amount_used", "target_date", "status", "achievement_notes"]
        widgets = {"target_date": forms.DateInput(attrs={"type": "date"}), "achievement_notes": forms.Textarea(attrs={"rows": 4})}


class SavingsTransactionForm(StyledModelForm):
    member = forms.ModelChoiceField(queryset=VSLAMember.objects.all(), widget=MemberSelect)

    class Meta:
        model = SavingsTransaction
        fields = ["group", "member", "transaction_type", "amount", "transaction_date", "week_ending", "receipt_no", "notes"]
        widgets = {"transaction_date": forms.DateInput(attrs={"type": "date"}),
                   "week_ending": forms.DateInput(attrs={"type": "date"}),
                   "notes": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["transaction_date"].initial = timezone.localdate()
        self.fields["week_ending"].initial = timezone.localdate()
        group_id = self.data.get("group") or self.initial.get("group") or getattr(self.instance, "group_id", None)
        if group_id:
            self.fields["member"].queryset = VSLAMember.objects.filter(group_id=group_id).order_by("last_name", "first_name")
        else:
            self.fields["member"].queryset = VSLAMember.objects.select_related("group").order_by("group__name", "last_name", "first_name")
        self.fields["member"].widget.member_groups = {
            str(pk): group_id for pk, group_id in VSLAMember.objects.values_list("pk", "group_id")
        }


class LoanForm(StyledModelForm):
    requested_amount = forms.DecimalField(label="Loan amount", min_value=Decimal("1"))
    member = forms.ModelChoiceField(queryset=VSLAMember.objects.all(), widget=MemberSelect)

    class Meta:
        model = Loan
        fields = ["group", "member", "requested_amount", "interest_rate", "duration_weeks", "application_date", "purpose"]
        widgets = {"application_date": forms.DateInput(attrs={"type": "date"}), "purpose": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        group_id = self.data.get("group") or self.initial.get("group") or getattr(self.instance, "group_id", None)
        if group_id:
            self.fields["member"].queryset = VSLAMember.objects.filter(group_id=group_id).order_by("last_name", "first_name")
        else:
            self.fields["member"].queryset = VSLAMember.objects.select_related("group").order_by("group__name", "last_name", "first_name")
        self.fields["member"].widget.member_groups = {
            str(pk): member_group_id
            for pk, member_group_id in VSLAMember.objects.values_list("pk", "group_id")
        }


class LoanRepaymentForm(StyledModelForm):
    class Meta:
        model = LoanRepayment
        fields = ["amount", "transaction_date", "receipt_no", "notes"]
        widgets = {"transaction_date": forms.DateInput(attrs={"type": "date"}), "notes": forms.Textarea(attrs={"rows": 2})}


class VSLA_MeetingForm(StyledModelForm):
    minutes_file = forms.FileField(
        label="Meeting minutes / agenda PDF",
        required=True,
        help_text="Upload the scanned meeting minutes containing the agenda (PDF only).",
    )
    recorded_by_member = forms.ModelChoiceField(
        queryset=VSLAMember.objects.none(),
        required=True,
        label="Recorded by (group secretary)",
        widget=MemberSelect,
    )

    class Meta:
        model = VSLA_Meeting
        fields = ["group", "meeting_date", "meeting_number", "venue", "minutes_file", "status", "recorded_by_member"]
        widgets = {"meeting_date": forms.DateInput(attrs={"type": "date"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        group_id = self.data.get("group") or self.initial.get("group") or getattr(self.instance, "group_id", None)
        secretaries = VSLAMember.objects.filter(position=VSLAMember.Position.SECRETARY).order_by("group__name", "last_name", "first_name")
        self.fields["recorded_by_member"].queryset = secretaries
        self.fields["recorded_by_member"].widget.member_groups = {
            str(pk): member_group_id for pk, member_group_id in secretaries.values_list("pk", "group_id")
        }
        if group_id:
            group_secretaries = secretaries.filter(group_id=group_id)
            self.fields["recorded_by_member"].queryset = group_secretaries
            if not self.data and group_secretaries.count() == 1:
                self.initial["recorded_by_member"] = group_secretaries.first().pk

    def clean(self):
        cleaned = super().clean()
        group = cleaned.get("group")
        secretary = cleaned.get("recorded_by_member")
        if group and secretary and secretary.group_id != group.pk:
            self.add_error("recorded_by_member", "Select a secretary assigned to the selected group.")
        return cleaned


class GroupActivityForm(StyledModelForm):
    class Meta:
        model = GroupActivity
        fields = ["group", "title", "activity_type", "activity_type_other", "start_date", "end_date", "facilitator", "venue", "participants_count", "description", "status", "notes"]
        widgets = {
            "start_date": forms.DateInput(attrs={"type": "date"}),
            "end_date": forms.DateInput(attrs={"type": "date"}),
            "description": forms.Textarea(attrs={"rows": 1}),
            "notes": forms.Textarea(attrs={"rows": 2}),
        }


class SocialFundTransactionForm(StyledModelForm):
    member = forms.ModelChoiceField(queryset=VSLAMember.objects.all(), required=False, widget=MemberSelect)

    class Meta:
        model = SocialFundTransaction
        fields = ["group", "member", "transaction_type", "beneficiary_name", "amount", "transaction_date", "receipt_no", "notes"]
        widgets = {"transaction_date": forms.DateInput(attrs={"type": "date"}), "notes": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        group_id = self.data.get("group") or self.initial.get("group") or getattr(self.instance, "group_id", None)
        if group_id:
            self.fields["member"].queryset = VSLAMember.objects.filter(group_id=group_id).order_by("last_name", "first_name")
        else:
            self.fields["member"].queryset = VSLAMember.objects.select_related("group").order_by("group__name", "last_name", "first_name")
        self.fields["member"].widget.member_groups = {
            str(pk): member_group_id
            for pk, member_group_id in VSLAMember.objects.values_list("pk", "group_id")
        }
