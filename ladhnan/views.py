# =============================================================
#  Ladhnan Nursing Home — views.py
#  All API views using Django REST Framework ViewSets.
#  Split into each app's views.py in your real project.
# =============================================================

from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken
from django.utils import timezone
from django.db.models import Q

from .models import (
    Staff, Patient, VitalSigns, ClinicalNote,
    LabOrder, LabResult, LabResultItem,
    Prescription, DrugInventory,
    AuditLog, Alert,
)
from .serializers import (
    LoginSerializer, StaffSerializer, StaffCreateSerializer,
    PatientListSerializer, PatientDetailSerializer,
    VitalSignsSerializer, ClinicalNoteSerializer,
    LabOrderSerializer, LabResultSerializer,
    PrescriptionListSerializer, PrescriptionDetailSerializer,
    DispenseSerializer, FlagSerializer,
    DrugInventorySerializer,
    AuditLogSerializer, AlertSerializer,
)


# ─────────────────────────────────────────────
#  HELPERS
# ─────────────────────────────────────────────

def log(user, action, obj):
    AuditLog.objects.create(
        user        = user,
        action      = action,
        model_name  = obj.__class__.__name__,
        object_id   = str(obj.pk),
        object_repr = str(obj),
    )


class IsClinicianOrAdmin(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.role in ("clinician", "admin")

class IsLabTechOrAdmin(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.role in ("labtech", "admin")

class IsPharmacistOrAdmin(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.role in ("pharmacist", "admin")


# ─────────────────────────────────────────────
#  AUTH
# ─────────────────────────────────────────────

class AuthViewSet(viewsets.ViewSet):
    permission_classes = [permissions.AllowAny]

    @action(detail=False, methods=["post"], url_path="login")
    def login(self, request):
        """
        POST /api/auth/login/
        Body: { email, password }
        Returns: { access, refresh, user }
        """
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user    = serializer.validated_data["user"]
        refresh = RefreshToken.for_user(user)
        log(user, "login", user)
        return Response({
            "access":  str(refresh.access_token),
            "refresh": str(refresh),
            "user":    StaffSerializer(user).data,
        })

    @action(detail=False, methods=["post"], url_path="logout",
            permission_classes=[permissions.IsAuthenticated])
    def logout(self, request):
        """
        POST /api/auth/logout/
        Body: { refresh }   — blacklists the token
        """
        try:
            token = RefreshToken(request.data["refresh"])
            token.blacklist()
        except Exception:
            pass
        log(request.user, "logout", request.user)
        return Response({"detail": "Logged out."})

    @action(detail=False, methods=["get"], url_path="me",
            permission_classes=[permissions.IsAuthenticated])
    def me(self, request):
        """GET /api/auth/me/ — returns current user's profile."""
        return Response(StaffSerializer(request.user).data)


# ─────────────────────────────────────────────
#  STAFF
# ─────────────────────────────────────────────

class StaffViewSet(viewsets.ModelViewSet):
    queryset           = Staff.objects.all().order_by("last_name")
    permission_classes = [permissions.IsAuthenticated]

    def get_serializer_class(self):
        if self.action == "create":
            return StaffCreateSerializer
        return StaffSerializer

    def get_permissions(self):
        # Only admins can create / delete staff
        if self.action in ("create", "destroy"):
            return [permissions.IsAuthenticated(), IsClinicianOrAdmin()]
        return super().get_permissions()


# ─────────────────────────────────────────────
#  PATIENTS
# ─────────────────────────────────────────────

class PatientViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = Patient.objects.select_related("attending_doctor").order_by("-admitted_at")
        # Filter by ward
        ward = self.request.query_params.get("ward")
        if ward:
            qs = qs.filter(ward=ward)
        # Filter by status
        patient_status = self.request.query_params.get("status")
        if patient_status:
            qs = qs.filter(status=patient_status)
        # Search by name or ID
        search = self.request.query_params.get("search")
        if search:
            qs = qs.filter(
                Q(first_name__icontains=search) |
                Q(last_name__icontains=search)  |
                Q(patient_id__icontains=search) |
                Q(national_id__icontains=search)
            )
        return qs

    def get_serializer_class(self):
        if self.action in ("retrieve", "update", "partial_update"):
            return PatientDetailSerializer
        return PatientListSerializer

    def perform_create(self, serializer):
        patient = serializer.save(registered_by=self.request.user)
        log(self.request.user, "create", patient)

    def perform_update(self, serializer):
        patient = serializer.save()
        log(self.request.user, "update", patient)

    # ── Vitals sub-resource ──────────────────────────
    @action(detail=True, methods=["get", "post"], url_path="vitals")
    def vitals(self, request, pk=None):
        patient = self.get_object()
        if request.method == "GET":
            qs  = patient.vitals.order_by("-recorded_at")[:20]
            ser = VitalSignsSerializer(qs, many=True)
            return Response(ser.data)
        # POST
        ser = VitalSignsSerializer(data=request.data, context={"request": request})
        ser.is_valid(raise_exception=True)
        v = ser.save(patient=patient, recorded_by=request.user)
        # Auto-raise alert if critical
        if v.is_critical:
            Alert.objects.create(
                patient  = patient,
                severity = "critical",
                title    = f"Critical vitals — {patient.full_name}",
                body     = f"BP {v.systolic_bp}/{v.diastolic_bp}, HR {v.heart_rate}, SpO₂ {v.spo2}%, Temp {v.temperature}°C",
            )
        log(request.user, "create", v)
        return Response(ser.data, status=status.HTTP_201_CREATED)

    # ── Notes sub-resource ───────────────────────────
    @action(detail=True, methods=["get", "post"], url_path="notes")
    def notes(self, request, pk=None):
        patient = self.get_object()
        if request.method == "GET":
            qs  = patient.notes.order_by("-created_at")
            ser = ClinicalNoteSerializer(qs, many=True)
            return Response(ser.data)
        ser = ClinicalNoteSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        note = ser.save(patient=patient, author=request.user)
        log(request.user, "create", note)
        return Response(ser.data, status=status.HTTP_201_CREATED)

    # ── Discharge ────────────────────────────────────
    @action(detail=True, methods=["patch"], url_path="discharge",
            permission_classes=[permissions.IsAuthenticated, IsClinicianOrAdmin])
    def discharge(self, request, pk=None):
        patient = self.get_object()
        patient.status        = "discharged"
        patient.discharged_at = timezone.now()
        patient.save()
        log(request.user, "update", patient)
        return Response({"detail": f"{patient.full_name} discharged."})


# ─────────────────────────────────────────────
#  LABORATORY
# ─────────────────────────────────────────────

class LabOrderViewSet(viewsets.ModelViewSet):
    serializer_class   = LabOrderSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs     = LabOrder.objects.select_related("patient", "ordered_by").order_by("-ordered_at")
        role   = self.request.user.role
        # Lab techs only see non-cancelled orders
        if role == "labtech":
            qs = qs.exclude(status="cancelled")
        priority = self.request.query_params.get("priority")
        if priority:
            qs = qs.filter(priority=priority)
        order_status = self.request.query_params.get("status")
        if order_status:
            qs = qs.filter(status=order_status)
        return qs

    def perform_create(self, serializer):
        if self.request.user.role not in ("clinician", "admin"):
            raise permissions.PermissionDenied("Only clinicians can place lab orders.")
        order = serializer.save(ordered_by=self.request.user)
        log(self.request.user, "create", order)

    # ── Mark sample received ─────────────────────────
    @action(detail=True, methods=["patch"], url_path="receive",
            permission_classes=[permissions.IsAuthenticated, IsLabTechOrAdmin])
    def receive(self, request, pk=None):
        order = self.get_object()
        order.status      = "received"
        order.received_at = timezone.now()
        order.processed_by= request.user
        order.save()
        log(request.user, "update", order)
        return Response({"detail": "Sample received."})

    # ── Submit result ────────────────────────────────
    @action(detail=True, methods=["post"], url_path="result",
            permission_classes=[permissions.IsAuthenticated, IsLabTechOrAdmin])
    def submit_result(self, request, pk=None):
        order = self.get_object()
        if hasattr(order, "result"):
            return Response({"detail": "Result already submitted."}, status=400)
        ser = LabResultSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        result = ser.save(order=order)
        # Fire alert if critical
        if result.is_critical:
            Alert.objects.create(
                patient  = order.patient,
                severity = "critical",
                title    = f"Critical lab result — {order.test_name}",
                body     = f"Order {order.order_id} for {order.patient.full_name}. Immediate review required.",
            )
        log(request.user, "create", result)
        return Response(LabResultSerializer(result).data, status=201)

    # ── Verify result ────────────────────────────────
    @action(detail=True, methods=["patch"], url_path="verify",
            permission_classes=[permissions.IsAuthenticated, IsLabTechOrAdmin])
    def verify(self, request, pk=None):
        order = self.get_object()
        if not hasattr(order, "result"):
            return Response({"detail": "No result to verify."}, status=400)
        order.result.verified_by = request.user
        order.result.verified_at = timezone.now()
        order.result.save()
        log(request.user, "verify", order.result)
        return Response({"detail": "Result verified and released to clinician."})


# ─────────────────────────────────────────────
#  PHARMACY
# ─────────────────────────────────────────────

class PrescriptionViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs   = Prescription.objects.select_related("patient", "prescribed_by").order_by("-prescribed_at")
        role = self.request.user.role
        rx_status = self.request.query_params.get("status")
        if rx_status:
            qs = qs.filter(status=rx_status)
        search = self.request.query_params.get("search")
        if search:
            qs = qs.filter(
                Q(patient__first_name__icontains=search) |
                Q(patient__last_name__icontains=search)  |
                Q(rx_id__icontains=search)
            )
        return qs

    def get_serializer_class(self):
        if self.action in ("retrieve", "create", "update", "partial_update"):
            return PrescriptionDetailSerializer
        return PrescriptionListSerializer

    def perform_create(self, serializer):
        if self.request.user.role not in ("clinician", "admin"):
            raise permissions.PermissionDenied("Only clinicians can write prescriptions.")
        rx = serializer.save(prescribed_by=self.request.user)
        log(self.request.user, "create", rx)

    # ── Dispense ─────────────────────────────────────
    @action(detail=True, methods=["patch"], url_path="dispense",
            permission_classes=[permissions.IsAuthenticated, IsPharmacistOrAdmin])
    def dispense(self, request, pk=None):
        rx  = self.get_object()
        if rx.status != "pending":
            return Response({"detail": f"Cannot dispense — status is '{rx.status}'."}, status=400)
        ser = DispenseSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        ser.save(prescription=rx, pharmacist=request.user)
        log(request.user, "dispense", rx)
        return Response({"detail": f"{rx.rx_id} dispensed successfully."})

    # ── Flag for review ───────────────────────────────
    @action(detail=True, methods=["patch"], url_path="flag",
            permission_classes=[permissions.IsAuthenticated, IsPharmacistOrAdmin])
    def flag(self, request, pk=None):
        rx  = self.get_object()
        ser = FlagSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        ser.save(prescription=rx)
        Alert.objects.create(
            patient  = rx.patient,
            severity = "warning",
            title    = f"Prescription flagged — {rx.rx_id}",
            body     = ser.validated_data["reason"],
        )
        log(request.user, "flag", rx)
        return Response({"detail": "Prescription flagged. Clinician will be notified."})


class DrugInventoryViewSet(viewsets.ModelViewSet):
    queryset           = DrugInventory.objects.all().order_by("drug_name")
    serializer_class   = DrugInventorySerializer
    permission_classes = [permissions.IsAuthenticated, IsPharmacistOrAdmin]

    def get_queryset(self):
        qs = super().get_queryset()
        low_stock = self.request.query_params.get("low_stock")
        if low_stock == "true":
            # Can't use property in queryset — use F expression comparison
            from django.db.models import F
            qs = qs.filter(stock__lte=F("reorder_level"))
        return qs

    def perform_update(self, serializer):
        item = serializer.save(updated_by=self.request.user)
        log(self.request.user, "update", item)


# ─────────────────────────────────────────────
#  CORE
# ─────────────────────────────────────────────

class AlertViewSet(viewsets.ModelViewSet):
    serializer_class   = AlertSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = Alert.objects.select_related("patient").order_by("-created_at")
        unresolved = self.request.query_params.get("unresolved")
        if unresolved == "true":
            qs = qs.filter(is_resolved=False)
        return qs

    @action(detail=True, methods=["patch"], url_path="resolve")
    def resolve(self, request, pk=None):
        alert             = self.get_object()
        alert.is_resolved = True
        alert.resolved_by = request.user
        alert.resolved_at = timezone.now()
        alert.save()
        return Response({"detail": "Alert resolved."})


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    """Read-only — audit logs must never be modified via API."""
    queryset           = AuditLog.objects.select_related("user").order_by("-timestamp")
    serializer_class   = AuditLogSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = super().get_queryset()
        user_id = self.request.query_params.get("user")
        if user_id:
            qs = qs.filter(user_id=user_id)
        model = self.request.query_params.get("model")
        if model:
            qs = qs.filter(model_name__iexact=model)
        return qs
