from decimal import Decimal
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator, FileExtensionValidator
from django.db import models, transaction
from django.db.models import Sum
from django.utils import timezone
from django.utils.text import slugify
from uuid import uuid4


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class VSLAGroup(TimeStampedModel):
    class Status(models.TextChoices):
        FORMING = "forming", "Forming"
        ACTIVE = "active", "Active"
        SUSPENDED = "suspended", "Suspended"
        CLOSED = "closed", "Closed"

    name = models.CharField(max_length=180)
    code = models.CharField(max_length=30, unique=True, blank=True)
    slug = models.SlugField(max_length=200, unique=True, blank=True)
    project_name = models.CharField(max_length=180, blank=True)
    donor_name = models.CharField(max_length=180, blank=True)
    district = models.CharField(max_length=100, blank=True)
    sub_county = models.CharField(max_length=100, blank=True)
    parish_or_village = models.CharField(max_length=160, blank=True)
    meeting_day = models.CharField(max_length=20, blank=True)
    meeting_location = models.CharField(max_length=200, blank=True)
    weekly_share_value = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("5000"), validators=[MinValueValidator(Decimal("0.01"))])
    max_shares_per_week = models.PositiveSmallIntegerField(default=5, validators=[MinValueValidator(1), MaxValueValidator(20)])
    loan_interest_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("5.00"), validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("100"))], help_text="Percentage per loan cycle; configure this to match the group's constitution.")
    loan_duration_weeks = models.PositiveSmallIntegerField(default=12, validators=[MinValueValidator(1), MaxValueValidator(104)])
    start_date = models.DateField(default=timezone.localdate)
    cycle_end_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.FORMING)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="vsla_groups_created")

    class Meta:
        ordering = ["name"]
        permissions = [("access_vsla", "Can access VSLA management module"), ("post_vsla_transactions", "Can post VSLA financial transactions")]
        indexes = [models.Index(fields=["status", "district"]), models.Index(fields=["project_name", "donor_name"])]

    def save(self, *args, **kwargs):
        if not self.code:
            self.code = f"VSLA-{timezone.localdate():%y%m}-{uuid4().hex[:6].upper()}"
        if not self.slug:
            base = slugify(self.name) or "vsla-group"
            self.slug = f"{base}-{uuid4().hex[:6]}"
        super().save(*args, **kwargs)

    @property
    def active_member_count(self):
        return self.members.filter(status=VSLAMember.Status.ACTIVE).count()

    @property
    def total_savings(self):
        return self.savings_transactions.filter(status=LedgerEntry.Status.POSTED, transaction_type=SavingsTransaction.Type.DEPOSIT).aggregate(v=Sum("amount"))["v"] or Decimal("0")

    def __str__(self):
        return f"{self.name} ({self.code})"


class VSLAMember(TimeStampedModel):
    class Gender(models.TextChoices):
        FEMALE = "female", "Female"
        MALE = "male", "Male"
        OTHER = "other", "Other / prefer not to say"

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"
        EXITED = "exited", "Exited"
        DECEASED = "deceased", "Deceased"

    class Position(models.TextChoices):
        CHAIRPERSON = "chairperson", "Chairperson"
        SECRETARY = "secretary", "Secretary"
        MEMBER = "member", "Member"
        OTHER = "other", "Other"

    group = models.ForeignKey(VSLAGroup, on_delete=models.PROTECT, related_name="members")
    member_no = models.CharField(max_length=40, unique=True, blank=True)
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    gender = models.CharField(max_length=10, choices=Gender.choices, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    phone = models.CharField(max_length=40, blank=True)
    national_id = models.CharField(max_length=80, blank=True)
    household_id = models.CharField(max_length=80, blank=True)
    village = models.CharField(max_length=160, blank=True)
    disability_inclusion = models.BooleanField(default=False)
    refugee_or_host_community = models.CharField(max_length=20, blank=True, choices=[("refugee", "Refugee"), ("host", "Host community"), ("other", "Other")])
    joined_on = models.DateField(default=timezone.localdate)
    exit_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE)
    position = models.CharField(max_length=20, choices=Position.choices, default=Position.MEMBER)
    position_other = models.CharField(max_length=120, blank=True)
    next_of_kin = models.CharField(max_length=160, blank=True)
    next_of_kin_phone = models.CharField(max_length=40, blank=True)
    consent_for_data = models.BooleanField(default=False, help_text="Record informed consent for collection and use of personal data.")
    notes = models.TextField(blank=True)
    registered_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="vsla_members_registered")

    class Meta:
        ordering = ["group__name", "last_name", "first_name"]
        indexes = [models.Index(fields=["group", "status"]), models.Index(fields=["last_name", "first_name"])]

    def save(self, *args, **kwargs):
        if not self.member_no:
            self.member_no = f"MEM-{timezone.localdate():%y%m}-{uuid4().hex[:7].upper()}"
        super().save(*args, **kwargs)

    def clean(self):
        super().clean()
        if self.position == self.Position.OTHER and not self.position_other.strip():
            raise ValidationError({"position_other": "Specify the member's position."})
        if self.position != self.Position.OTHER:
            self.position_other = ""

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip()

    def __str__(self):
        return f"{self.full_name} ({self.member_no})"



class VSLAMemberGoal(TimeStampedModel):
    class Status(models.TextChoices):
        PLANNED = "planned", "Planned"
        IN_PROGRESS = "in_progress", "In progress"
        ACHIEVED = "achieved", "Achieved"
        PAUSED = "paused", "Paused"

    member = models.ForeignKey(VSLAMember, on_delete=models.CASCADE, related_name="goals")
    name = models.CharField(max_length=180)
    target_amount = models.DecimalField(max_digits=14, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    amount_used = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"), validators=[MinValueValidator(Decimal("0"))])
    target_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PLANNED)
    achievement_notes = models.TextField(blank=True, help_text="Record the achievement or improvement made with savings.")

    class Meta:
        ordering = ["status", "target_date", "-created_at"]
        indexes = [models.Index(fields=["member", "status"])]

    @property
    def progress_percentage(self):
        return min(100, int((self.amount_used / self.target_amount) * 100)) if self.target_amount else 0

    @property
    def remaining_amount(self):
        return max(Decimal("0.00"), self.target_amount - self.amount_used)

    def __str__(self):
        return f"{self.member} — {self.name}"


class LedgerEntry(TimeStampedModel):
    class Status(models.TextChoices):
        POSTED = "posted", "Posted"
        VOID = "void", "Voided"

    transaction_ref = models.CharField(max_length=40, unique=True, blank=True, editable=False)
    amount = models.DecimalField(max_digits=14, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    transaction_date = models.DateField(default=timezone.localdate)
    receipt_no = models.CharField(max_length=80, blank=True)
    notes = models.TextField(blank=True)
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.POSTED)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="%(class)s_recorded")
    voided_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="%(class)s_voided")
    void_reason = models.TextField(blank=True)

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if not self.transaction_ref:
            self.transaction_ref = f"TX-{uuid4().hex[:12].upper()}"
        super().save(*args, **kwargs)


class SavingsTransaction(LedgerEntry):
    class Type(models.TextChoices):
        DEPOSIT = "deposit", "Weekly savings deposit"
        WITHDRAWAL = "withdrawal", "Approved withdrawal"
        SHARE_OUT = "share_out", "Cycle share-out"

    group = models.ForeignKey(VSLAGroup, on_delete=models.PROTECT, related_name="savings_transactions")
    member = models.ForeignKey(VSLAMember, on_delete=models.PROTECT, related_name="savings_transactions")
    transaction_type = models.CharField(max_length=12, choices=Type.choices, default=Type.DEPOSIT)
    week_ending = models.DateField(default=timezone.localdate)

    class Meta:
        ordering = ["-transaction_date", "-created_at"]
        indexes = [models.Index(fields=["group", "transaction_date"]), models.Index(fields=["member", "week_ending"])]

    def clean(self):
        if self.member_id and self.group_id and self.member.group_id != self.group_id:
            raise ValidationError("The selected member does not belong to this VSLA group.")
        if self.transaction_type == self.Type.WITHDRAWAL:
            available = self.member.savings_transactions.filter(status=LedgerEntry.Status.POSTED).aggregate(
                deposits=Sum("amount", filter=models.Q(transaction_type=self.Type.DEPOSIT)),
                withdrawals=Sum("amount", filter=models.Q(transaction_type__in=[self.Type.WITHDRAWAL, self.Type.SHARE_OUT])),
            )
            balance = (available["deposits"] or Decimal("0")) - (available["withdrawals"] or Decimal("0"))
            if self.pk:
                old = SavingsTransaction.objects.filter(pk=self.pk, status=LedgerEntry.Status.POSTED).first()
                if old and old.transaction_type == self.Type.WITHDRAWAL:
                    balance += old.amount
            if self.amount > balance:
                raise ValidationError("Withdrawal exceeds the member's available savings balance.")

    def __str__(self):
        return f"{self.transaction_ref} — {self.member}"


class Loan(TimeStampedModel):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        CLOSED = "closed", "Repaid / closed"
        DEFAULTED = "defaulted", "Defaulted"

    group = models.ForeignKey(VSLAGroup, on_delete=models.PROTECT, related_name="loans")
    member = models.ForeignKey(VSLAMember, on_delete=models.PROTECT, related_name="loans")
    loan_no = models.CharField(max_length=40, unique=True, blank=True)
    requested_amount = models.DecimalField(max_digits=14, decimal_places=2, validators=[MinValueValidator(Decimal("1"))])
    interest_rate = models.DecimalField(max_digits=5, decimal_places=2, validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("100"))])
    duration_weeks = models.PositiveSmallIntegerField(default=12, validators=[MinValueValidator(1), MaxValueValidator(104)])
    purpose = models.TextField()
    application_date = models.DateField(default=timezone.localdate)
    due_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-application_date", "-created_at"]
        indexes = [models.Index(fields=["group", "status"]), models.Index(fields=["member", "status"])]

    def save(self, *args, **kwargs):
        if not self.loan_no:
            self.loan_no = f"LN-{timezone.localdate():%y%m}-{uuid4().hex[:7].upper()}"
        super().save(*args, **kwargs)

    def clean(self):
        if self.member_id and self.group_id and self.member.group_id != self.group_id:
            raise ValidationError("The selected member does not belong to this VSLA group.")

    @property
    def principal(self):
        return self.requested_amount

    @property
    def interest_amount(self):
        return (self.principal * self.interest_rate / Decimal("100")).quantize(Decimal("0.01"))

    @property
    def total_due(self):
        return self.principal + self.interest_amount

    @property
    def total_repaid(self):
        return self.repayments.filter(status=LedgerEntry.Status.POSTED).aggregate(v=Sum("amount"))["v"] or Decimal("0")

    @property
    def outstanding_balance(self):
        return max(Decimal("0"), self.total_due - self.total_repaid)

    def __str__(self):
        return f"{self.loan_no} — {self.member}"


class LoanRepayment(LedgerEntry):
    loan = models.ForeignKey(Loan, on_delete=models.PROTECT, related_name="repayments")

    class Meta:
        ordering = ["-transaction_date", "-created_at"]
        indexes = [models.Index(fields=["loan", "transaction_date"])]

    def clean(self):
        if self.loan_id and self.loan.status not in [Loan.Status.ACTIVE, Loan.Status.CLOSED]:
            raise ValidationError("Repayments can only be recorded against an active loan.")
        if self.loan_id and self.amount > self.loan.outstanding_balance:
            raise ValidationError(
                f"Repayment cannot exceed the outstanding loan balance of "
                f"UGX {self.loan.outstanding_balance:,.2f}."
            )

    def save(self, *args, **kwargs):
        self.full_clean()
        with transaction.atomic():
            super().save(*args, **kwargs)
            loan = Loan.objects.select_for_update().get(pk=self.loan_id)
            if loan.outstanding_balance <= 0 and loan.status == Loan.Status.ACTIVE:
                loan.status = Loan.Status.CLOSED
                loan.closed_at = timezone.now()
                loan.save(update_fields=["status", "closed_at", "updated_at"])


class VSLA_Meeting(TimeStampedModel):
    class Status(models.TextChoices):
        PLANNED = "planned", "Planned"
        HELD = "held", "Held"
        CANCELLED = "cancelled", "Cancelled"

    group = models.ForeignKey(VSLAGroup, on_delete=models.PROTECT, related_name="meetings")
    meeting_date = models.DateField(default=timezone.localdate)
    meeting_number = models.PositiveIntegerField(null=True, blank=True)
    venue = models.CharField(max_length=200, blank=True)
    # Kept for compatibility with older records; new meetings use minutes_file.
    agenda = models.TextField(blank=True)
    minutes = models.TextField(blank=True)
    minutes_file = models.FileField(
        upload_to="vsla/meeting_minutes/%Y/%m/",
        blank=True,
        null=True,
        validators=[FileExtensionValidator(allowed_extensions=["pdf"])],
        help_text="Upload the scanned meeting minutes containing the agenda (PDF only).",
    )
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PLANNED)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="vsla_meetings_recorded")
    recorded_by_member = models.ForeignKey(
        VSLAMember,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="meetings_recorded_as_secretary",
    )

    class Meta:
        ordering = ["-meeting_date"]
        constraints = [models.UniqueConstraint(fields=["group", "meeting_date"], name="unique_vsla_group_meeting_date")]

    def __str__(self):
        return f"{self.group.name} — {self.meeting_date}"


class GroupActivity(TimeStampedModel):
    class ActivityType(models.TextChoices):
        TRAINING = "training", "Training"
        MEETING = "meeting", "Group meeting"
        OUTREACH = "outreach", "Outreach / sensitisation"
        LIVELIHOOD = "livelihood", "Livelihood activity"
        FINANCIAL = "financial", "Financial literacy"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        PLANNED = "planned", "Planned"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    group = models.ForeignKey(VSLAGroup, on_delete=models.PROTECT, related_name="activities")
    title = models.CharField(max_length=200)
    activity_type = models.CharField(max_length=20, choices=ActivityType.choices, default=ActivityType.OTHER)
    activity_type_other = models.CharField(max_length=120, blank=True)
    start_date = models.DateField(default=timezone.localdate)
    end_date = models.DateField(null=True, blank=True)
    facilitator = models.CharField(max_length=180, blank=True)
    venue = models.CharField(max_length=200, blank=True)
    participants_count = models.PositiveIntegerField(null=True, blank=True)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PLANNED)
    notes = models.TextField(blank=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="vsla_group_activities_recorded")

    class Meta:
        ordering = ["-start_date", "-created_at"]
        indexes = [models.Index(fields=["group", "start_date"]), models.Index(fields=["status", "activity_type"])]

    def clean(self):
        super().clean()
        if self.activity_type == self.ActivityType.OTHER and not self.activity_type_other.strip():
            raise ValidationError({"activity_type_other": "Specify the activity type."})
        if self.activity_type != self.ActivityType.OTHER:
            self.activity_type_other = ""
        if self.end_date and self.start_date and self.end_date < self.start_date:
            raise ValidationError({"end_date": "The end date cannot be before the start date."})

    def __str__(self):
        return f"{self.group.name} — {self.title}"


class MeetingAttendance(TimeStampedModel):
    meeting = models.ForeignKey(VSLA_Meeting, on_delete=models.CASCADE, related_name="attendance")
    member = models.ForeignKey(VSLAMember, on_delete=models.PROTECT, related_name="meeting_attendance")
    present = models.BooleanField(default=True)
    remarks = models.CharField(max_length=250, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["meeting", "member"], name="unique_vsla_meeting_member")]

    def clean(self):
        if self.meeting_id and self.member_id and self.meeting.group_id != self.member.group_id:
            raise ValidationError("Attendance member must belong to the meeting's VSLA group.")


class SocialFundTransaction(LedgerEntry):
    class Type(models.TextChoices):
        CONTRIBUTION = "contribution", "Contribution"
        SUPPORT = "support", "Emergency support / payout"

    group = models.ForeignKey(VSLAGroup, on_delete=models.PROTECT, related_name="social_fund_transactions")
    member = models.ForeignKey(VSLAMember, null=True, blank=True, on_delete=models.PROTECT, related_name="social_fund_transactions")
    transaction_type = models.CharField(max_length=12, choices=Type.choices, default=Type.CONTRIBUTION)
    beneficiary_name = models.CharField(max_length=160, blank=True)

    class Meta:
        ordering = ["-transaction_date", "-created_at"]

    def clean(self):
        if self.member_id and self.group_id and self.member.group_id != self.group_id:
            raise ValidationError("The selected member does not belong to this VSLA group.")
