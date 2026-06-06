# =============================================================
#  Ladhnan Nursing Home — models.py
#  Single-file overview of ALL models across every Django app.
#  In your real project, split these into each app's models.py:
#    accounts/models.py  → Staff, Role
#    patients/models.py  → Patient, VitalSigns, ClinicalNote
#    lab/models.py       → LabOrder, LabResult, LabResultItem
#    pharmacy/models.py  → Prescription, PrescriptionItem, DrugInventory
#    core/models.py      → AuditLog, Alert
# =============================================================

from django.db import models
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.utils import timezone


# ─────────────────────────────────────────────
#  ACCOUNTS  (accounts/models.py)
# ─────────────────────────────────────────────

class Role(models.TextChoices):
    CLINICIAN   = "clinician",   "Clinician / Doctor"
    LAB_TECH    = "labtech",     "Laboratory Technician"
    PHARMACIST  = "pharmacist",  "Pharmacist"
    NURSE       = "nurse",       "Nurse"
    ADMIN       = "admin",       "Administrator"


class StaffManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Email is required")
        email = self.normalize_email(email)
        user  = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("role", Role.ADMIN)
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        return self.create_user(email, password, **extra_fields)


class Staff(AbstractBaseUser, PermissionsMixin):
    """Custom user model — one row per clinical staff member."""

    # Identity
    email        = models.EmailField(unique=True)
    first_name   = models.CharField(max_length=100)
    last_name    = models.CharField(max_length=100)
    role         = models.CharField(max_length=20, choices=Role.choices, default=Role.CLINICIAN)
    department   = models.CharField(max_length=100, blank=True)
    license_no   = models.CharField(max_length=50, blank=True, help_text="Professional license / KMPDC number")
    phone        = models.CharField(max_length=20, blank=True)
    avatar       = models.ImageField(upload_to="staff/avatars/", blank=True, null=True)

    # Django internals
    is_active    = models.BooleanField(default=True)
    is_staff     = models.BooleanField(default=False)   # Django admin access
    date_joined  = models.DateTimeField(default=timezone.now)
    last_login   = models.DateTimeField(null=True, blank=True)

    objects      = StaffManager()

    USERNAME_FIELD  = "email"
    REQUIRED_FIELDS = ["first_name", "last_name", "role"]

    class Meta:
        verbose_name        = "Staff Member"
        verbose_name_plural = "Staff Members"
        ordering            = ["last_name", "first_name"]

    def __str__(self):
        return f"{self.get_full_name()} ({self.get_role_display()})"

    def get_full_name(self):
        return f"{self.first_name} {self.last_name}".strip()


# ─────────────────────────────────────────────
#  PATIENTS  (patients/models.py)
# ─────────────────────────────────────────────

class BloodGroup(models.TextChoices):
    A_POS  = "A+",  "A+"
    A_NEG  = "A-",  "A-"
    B_POS  = "B+",  "B+"
    B_NEG  = "B-",  "B-"
    O_POS  = "O+",  "O+"
    O_NEG  = "O-",  "O-"
    AB_POS = "AB+", "AB+"
    AB_NEG = "AB-", "AB-"
    UNKNOWN = "?",  "Unknown"


class PatientStatus(models.TextChoices):
    STABLE    = "stable",    "Stable"
    IMPROVING = "improving", "Improving"
    CRITICAL  = "critical",  "Critical"
    DISCHARGED= "discharged","Discharged"
    DECEASED  = "deceased",  "Deceased"


class Ward(models.TextChoices):
    WARD_A   = "ward_a",   "Ward A — General"
    WARD_B   = "ward_b",   "Ward B — General"
    WARD_C   = "ward_c",   "Ward C — General"
    MATERNITY= "maternity","Maternity"
    ICU      = "icu",      "ICU"
    PAEDS    = "paeds",    "Paediatrics"


class Patient(models.Model):
    """Master patient record."""

    # Auto-generated patient ID: LNH-0001 … LNH-9999
    patient_id    = models.CharField(max_length=12, unique=True, editable=False)

    # Demographics
    first_name    = models.CharField(max_length=100)
    last_name     = models.CharField(max_length=100)
    date_of_birth = models.DateField()
    gender        = models.CharField(max_length=10, choices=[("M","Male"),("F","Female"),("O","Other")])
    national_id   = models.CharField(max_length=20, unique=True, blank=True, null=True)
    phone         = models.CharField(max_length=20, blank=True)
    address       = models.TextField(blank=True)
    next_of_kin   = models.CharField(max_length=200, blank=True)
    nok_phone     = models.CharField(max_length=20, blank=True)

    # Clinical
    blood_group   = models.CharField(max_length=3, choices=BloodGroup.choices, default=BloodGroup.UNKNOWN)
    allergies     = models.TextField(blank=True, help_text="Comma-separated list of known allergies")
    chronic_conditions = models.TextField(blank=True)

    # Admission
    ward          = models.CharField(max_length=20, choices=Ward.choices, blank=True)
    bed_number    = models.CharField(max_length=10, blank=True)
    admitted_at   = models.DateTimeField(null=True, blank=True)
    discharged_at = models.DateTimeField(null=True, blank=True)
    status        = models.CharField(max_length=20, choices=PatientStatus.choices, default=PatientStatus.STABLE)
    attending_doctor = models.ForeignKey(
        Staff, null=True, blank=True,
        on_delete=models.SET_NULL,
        related_name="patients",
        limit_choices_to={"role": Role.CLINICIAN},
    )

    # Metadata
    registered_by = models.ForeignKey(Staff, null=True, on_delete=models.SET_NULL, related_name="registered_patients")
    created_at    = models.DateTimeField(auto_now_add=True)
    updated_at    = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-admitted_at"]

    def __str__(self):
        return f"{self.patient_id} — {self.first_name} {self.last_name}"

    def save(self, *args, **kwargs):
        if not self.patient_id:
            last = Patient.objects.order_by("id").last()
            next_num = (last.id + 1) if last else 1
            self.patient_id = f"LNH-{next_num:04d}"
        super().save(*args, **kwargs)

    @property
    def age(self):
        today = timezone.now().date()
        dob   = self.date_of_birth
        return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"


class VitalSigns(models.Model):
    """One observation set per recording session."""

    patient         = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="vitals")
    recorded_by     = models.ForeignKey(Staff, null=True, on_delete=models.SET_NULL, related_name="recorded_vitals")
    recorded_at     = models.DateTimeField(default=timezone.now)

    # Observations
    systolic_bp     = models.PositiveSmallIntegerField(null=True, blank=True, help_text="mmHg")
    diastolic_bp    = models.PositiveSmallIntegerField(null=True, blank=True, help_text="mmHg")
    heart_rate      = models.PositiveSmallIntegerField(null=True, blank=True, help_text="bpm")
    respiratory_rate= models.PositiveSmallIntegerField(null=True, blank=True, help_text="breaths/min")
    temperature     = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True, help_text="°C")
    spo2            = models.PositiveSmallIntegerField(null=True, blank=True, help_text="% SpO₂")
    weight_kg       = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    height_cm       = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    blood_glucose   = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True, help_text="mmol/L")
    notes           = models.TextField(blank=True)

    class Meta:
        ordering = ["-recorded_at"]

    def __str__(self):
        return f"Vitals for {self.patient.full_name} at {self.recorded_at:%Y-%m-%d %H:%M}"

    @property
    def is_critical(self):
        checks = [
            self.systolic_bp  and (self.systolic_bp  > 180 or self.systolic_bp  < 90),
            self.diastolic_bp and  self.diastolic_bp > 110,
            self.heart_rate   and (self.heart_rate   > 120 or self.heart_rate   < 40),
            self.spo2         and  self.spo2         < 92,
            self.temperature  and (self.temperature  > 39.5 or self.temperature < 35.0),
        ]
        return any(checks)


class ClinicalNote(models.Model):
    """SOAP note per consultation."""

    NoteType = models.TextChoices  # defined inline below as choices
    TYPE_CHOICES = [
        ("soap",       "SOAP Note"),
        ("progress",   "Progress Note"),
        ("discharge",  "Discharge Summary"),
        ("handover",   "Handover"),
        ("procedure",  "Procedure Note"),
    ]

    patient      = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="notes")
    author       = models.ForeignKey(Staff, null=True, on_delete=models.SET_NULL, related_name="notes")
    note_type    = models.CharField(max_length=20, choices=TYPE_CHOICES, default="soap")
    subjective   = models.TextField(blank=True, help_text="Patient's reported symptoms")
    objective    = models.TextField(blank=True, help_text="Examination findings")
    assessment   = models.TextField(blank=True, help_text="Diagnosis / impression")
    plan         = models.TextField(blank=True, help_text="Management plan")
    created_at   = models.DateTimeField(auto_now_add=True)
    updated_at   = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_note_type_display()} — {self.patient.full_name} ({self.created_at:%d %b %Y})"


# ─────────────────────────────────────────────
#  LABORATORY  (lab/models.py)
# ─────────────────────────────────────────────

class LabPriority(models.TextChoices):
    ROUTINE = "routine", "Routine"
    URGENT  = "urgent",  "Urgent"
    STAT    = "stat",    "STAT"


class LabOrderStatus(models.TextChoices):
    PENDING    = "pending",    "Pending"
    RECEIVED   = "received",   "Sample Received"
    PROCESSING = "processing", "Processing"
    COMPLETE   = "complete",   "Complete"
    CANCELLED  = "cancelled",  "Cancelled"


class LabOrder(models.Model):
    """A clinician's request for one or more tests on a patient."""

    order_id      = models.CharField(max_length=12, unique=True, editable=False)
    patient       = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="lab_orders")
    ordered_by    = models.ForeignKey(Staff, null=True, on_delete=models.SET_NULL,
                                       related_name="lab_orders_placed",
                                       limit_choices_to={"role": Role.CLINICIAN})
    processed_by  = models.ForeignKey(Staff, null=True, blank=True, on_delete=models.SET_NULL,
                                       related_name="lab_orders_processed",
                                       limit_choices_to={"role": Role.LAB_TECH})

    test_name     = models.CharField(max_length=200)
    test_code     = models.CharField(max_length=20, blank=True, help_text="Internal lab code")
    sample_type   = models.CharField(max_length=50, blank=True,
                                      help_text="Venous blood, urine, sputum …")
    priority      = models.CharField(max_length=10, choices=LabPriority.choices, default=LabPriority.ROUTINE)
    clinical_notes= models.TextField(blank=True)
    status        = models.CharField(max_length=20, choices=LabOrderStatus.choices, default=LabOrderStatus.PENDING)

    ordered_at    = models.DateTimeField(default=timezone.now)
    received_at   = models.DateTimeField(null=True, blank=True)
    completed_at  = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-ordered_at"]

    def __str__(self):
        return f"{self.order_id} — {self.test_name} for {self.patient.full_name}"

    def save(self, *args, **kwargs):
        if not self.order_id:
            last = LabOrder.objects.order_by("id").last()
            next_num = (last.id + 1) if last else 1
            self.order_id = f"ORD-{next_num:04d}"
        super().save(*args, **kwargs)


class LabResult(models.Model):
    """Overall result record linked to an order."""

    order         = models.OneToOneField(LabOrder, on_delete=models.CASCADE, related_name="result")
    verified_by   = models.ForeignKey(Staff, null=True, blank=True, on_delete=models.SET_NULL,
                                       related_name="verified_results")
    summary       = models.TextField(blank=True)
    is_critical   = models.BooleanField(default=False, help_text="Triggers immediate alert to clinician")
    reported_at   = models.DateTimeField(auto_now_add=True)
    verified_at   = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Result for {self.order.order_id}"


class LabResultItem(models.Model):
    """One parameter row inside a lab result (e.g. Haemoglobin = 11.2 g/dL)."""

    FLAG_CHOICES = [("H","High"),("L","Low"),("N","Normal"),("C","Critical")]

    result        = models.ForeignKey(LabResult, on_delete=models.CASCADE, related_name="items")
    parameter     = models.CharField(max_length=100, help_text="e.g. Haemoglobin")
    value         = models.CharField(max_length=50,  help_text="Numeric or text result")
    unit          = models.CharField(max_length=30,  blank=True, help_text="e.g. g/dL")
    reference_low = models.CharField(max_length=20,  blank=True)
    reference_high= models.CharField(max_length=20,  blank=True)
    flag          = models.CharField(max_length=1, choices=FLAG_CHOICES, default="N")

    class Meta:
        order_with_respect_to = "result"

    def __str__(self):
        return f"{self.parameter}: {self.value} {self.unit} [{self.flag}]"


# ─────────────────────────────────────────────
#  PHARMACY  (pharmacy/models.py)
# ─────────────────────────────────────────────

class RxStatus(models.TextChoices):
    PENDING   = "pending",   "Pending"
    VERIFIED  = "verified",  "Verified"
    DISPENSED = "dispensed", "Dispensed"
    CANCELLED = "cancelled", "Cancelled"
    FLAGGED   = "flagged",   "Flagged — Review"


class RouteChoices(models.TextChoices):
    ORAL     = "oral",     "Oral"
    IV       = "iv",       "Intravenous"
    IM       = "im",       "Intramuscular"
    SC       = "sc",       "Subcutaneous"
    TOPICAL  = "topical",  "Topical"
    INHALED  = "inhaled",  "Inhaled"
    RECTAL   = "rectal",   "Rectal"
    SUBLINGUAL = "sl",     "Sublingual"


class Prescription(models.Model):
    """A clinician's prescription — may contain multiple drug items."""

    rx_id        = models.CharField(max_length=12, unique=True, editable=False)
    patient      = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="prescriptions")
    prescribed_by= models.ForeignKey(Staff, null=True, on_delete=models.SET_NULL,
                                      related_name="prescriptions_written",
                                      limit_choices_to={"role": Role.CLINICIAN})
    dispensed_by = models.ForeignKey(Staff, null=True, blank=True, on_delete=models.SET_NULL,
                                      related_name="prescriptions_dispensed",
                                      limit_choices_to={"role": Role.PHARMACIST})

    status       = models.CharField(max_length=20, choices=RxStatus.choices, default=RxStatus.PENDING)
    diagnosis    = models.CharField(max_length=300, blank=True)
    notes        = models.TextField(blank=True, help_text="Special instructions / allergy checks")
    flag_reason  = models.TextField(blank=True, help_text="Pharmacist's flag note")

    prescribed_at= models.DateTimeField(default=timezone.now)
    dispensed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-prescribed_at"]

    def __str__(self):
        return f"{self.rx_id} — {self.patient.full_name}"

    def save(self, *args, **kwargs):
        if not self.rx_id:
            last = Prescription.objects.order_by("id").last()
            next_num = (last.id + 1) if last else 1
            self.rx_id = f"RX-{next_num:04d}"
        super().save(*args, **kwargs)


class PrescriptionItem(models.Model):
    """One drug line inside a prescription."""

    FREQ_CHOICES = [
        ("od",    "Once daily"),
        ("bd",    "Twice daily"),
        ("tds",   "Three times daily"),
        ("qid",   "Four times daily"),
        ("prn",   "PRN (as needed)"),
        ("stat",  "Stat (single dose)"),
        ("nocte", "At night"),
        ("mane",  "In the morning"),
    ]

    prescription = models.ForeignKey(Prescription, on_delete=models.CASCADE, related_name="items")
    drug_name    = models.CharField(max_length=200)
    dose         = models.CharField(max_length=50,  help_text="e.g. 500mg, 1g")
    route        = models.CharField(max_length=10, choices=RouteChoices.choices, default=RouteChoices.ORAL)
    frequency    = models.CharField(max_length=10, choices=FREQ_CHOICES, default="od")
    duration     = models.CharField(max_length=50,  help_text="e.g. 7 days, 2 weeks")
    quantity     = models.PositiveSmallIntegerField(default=1)
    instructions = models.TextField(blank=True, help_text="Patient-facing instructions")

    def __str__(self):
        return f"{self.drug_name} {self.dose} {self.get_route_display()} {self.get_frequency_display()}"


class DrugInventory(models.Model):
    """Pharmacy stock record per drug."""

    drug_name    = models.CharField(max_length=200)
    generic_name = models.CharField(max_length=200, blank=True)
    category     = models.CharField(max_length=100, blank=True)
    unit         = models.CharField(max_length=30, help_text="Tablets, vials, ampoules …")
    stock        = models.PositiveIntegerField(default=0)
    reorder_level= models.PositiveIntegerField(default=50, help_text="Trigger reorder below this quantity")
    expiry_date  = models.DateField(null=True, blank=True)
    location     = models.CharField(max_length=100, blank=True, help_text="Shelf / bin location")
    updated_at   = models.DateTimeField(auto_now=True)
    updated_by   = models.ForeignKey(Staff, null=True, blank=True, on_delete=models.SET_NULL)

    class Meta:
        verbose_name_plural = "Drug inventory"
        ordering = ["drug_name"]

    def __str__(self):
        return f"{self.drug_name} — {self.stock} {self.unit}"

    @property
    def is_low_stock(self):
        return self.stock <= self.reorder_level


# ─────────────────────────────────────────────
#  CORE  (core/models.py)
# ─────────────────────────────────────────────

class AuditLog(models.Model):
    """Immutable record of every significant action in the system."""

    ACTION_CHOICES = [
        ("create",   "Created"),
        ("update",   "Updated"),
        ("delete",   "Deleted"),
        ("view",     "Viewed"),
        ("login",    "Logged In"),
        ("logout",   "Logged Out"),
        ("dispense", "Dispensed"),
        ("verify",   "Verified"),
        ("flag",     "Flagged"),
    ]

    user         = models.ForeignKey(Staff, null=True, on_delete=models.SET_NULL)
    action       = models.CharField(max_length=20, choices=ACTION_CHOICES)
    model_name   = models.CharField(max_length=100, help_text="e.g. Patient, LabOrder")
    object_id    = models.CharField(max_length=50,  blank=True)
    object_repr  = models.CharField(max_length=300, blank=True)
    ip_address   = models.GenericIPAddressField(null=True, blank=True)
    timestamp    = models.DateTimeField(auto_now_add=True)
    extra        = models.JSONField(default=dict, blank=True, help_text="Arbitrary extra context")

    class Meta:
        ordering = ["-timestamp"]

    def __str__(self):
        return f"[{self.timestamp:%Y-%m-%d %H:%M}] {self.user} {self.action} {self.model_name}:{self.object_id}"


class Alert(models.Model):
    """System-generated clinical alert (e.g. critical vitals, STAT result)."""

    SEVERITY = [("critical","Critical"),("warning","Warning"),("info","Info")]

    patient      = models.ForeignKey(Patient, null=True, blank=True, on_delete=models.CASCADE, related_name="alerts")
    severity     = models.CharField(max_length=10, choices=SEVERITY, default="info")
    title        = models.CharField(max_length=200)
    body         = models.TextField(blank=True)
    is_resolved  = models.BooleanField(default=False)
    resolved_by  = models.ForeignKey(Staff, null=True, blank=True, on_delete=models.SET_NULL, related_name="resolved_alerts")
    created_at   = models.DateTimeField(auto_now_add=True)
    resolved_at  = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"[{self.severity.upper()}] {self.title}"
