# =============================================================
#  Ladhnan Nursing Home — serializers.py
#  Converts Django model instances ↔ JSON for the REST API.
#  In your real project split into each app's serializers.py:
#    accounts/serializers.py
#    patients/serializers.py
#    lab/serializers.py
#    pharmacy/serializers.py
# =============================================================

from rest_framework import serializers
from django.contrib.auth import authenticate
from django.utils import timezone
from .models import (
    Staff, Patient, VitalSigns, ClinicalNote,
    LabOrder, LabResult, LabResultItem,
    Prescription, PrescriptionItem, DrugInventory,
    AuditLog, Alert,
)


# ─────────────────────────────────────────────
#  ACCOUNTS
# ─────────────────────────────────────────────

class LoginSerializer(serializers.Serializer):
    email    = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate(self, data):
        user = authenticate(email=data["email"], password=data["password"])
        if not user:
            raise serializers.ValidationError("Invalid credentials.")
        if not user.is_active:
            raise serializers.ValidationError("Account is inactive.")
        data["user"] = user
        return data


class StaffSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()

    class Meta:
        model  = Staff
        fields = [
            "id", "email", "first_name", "last_name", "full_name",
            "role", "department", "license_no", "phone", "is_active", "date_joined",
        ]
        read_only_fields = ["id", "date_joined"]

    def get_full_name(self, obj):
        return obj.get_full_name()


class StaffCreateSerializer(serializers.ModelSerializer):
    password  = serializers.CharField(write_only=True, min_length=8)
    password2 = serializers.CharField(write_only=True, label="Confirm password")

    class Meta:
        model  = Staff
        fields = [
            "email", "first_name", "last_name", "role",
            "department", "license_no", "phone", "password", "password2",
        ]

    def validate(self, data):
        if data["password"] != data.pop("password2"):
            raise serializers.ValidationError({"password2": "Passwords do not match."})
        return data

    def create(self, validated_data):
        password = validated_data.pop("password")
        staff    = Staff(**validated_data)
        staff.set_password(password)
        staff.save()
        return staff


# ─────────────────────────────────────────────
#  PATIENTS
# ─────────────────────────────────────────────

class VitalSignsSerializer(serializers.ModelSerializer):
    recorded_by_name = serializers.StringRelatedField(source="recorded_by", read_only=True)
    is_critical      = serializers.ReadOnlyField()

    class Meta:
        model  = VitalSigns
        fields = [
            "id", "patient", "recorded_by", "recorded_by_name", "recorded_at",
            "systolic_bp", "diastolic_bp", "heart_rate", "respiratory_rate",
            "temperature", "spo2", "weight_kg", "height_cm", "blood_glucose",
            "notes", "is_critical",
        ]
        read_only_fields = ["id", "recorded_at"]

    def validate(self, data):
        # Auto-set recorded_by to request user if not provided
        request = self.context.get("request")
        if request and not data.get("recorded_by"):
            data["recorded_by"] = request.user
        return data


class ClinicalNoteSerializer(serializers.ModelSerializer):
    author_name = serializers.StringRelatedField(source="author", read_only=True)

    class Meta:
        model  = ClinicalNote
        fields = [
            "id", "patient", "author", "author_name", "note_type",
            "subjective", "objective", "assessment", "plan",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class PatientListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for list views — no nested relations."""
    age             = serializers.ReadOnlyField()
    full_name       = serializers.ReadOnlyField()
    attending_doctor_name = serializers.StringRelatedField(source="attending_doctor", read_only=True)

    class Meta:
        model  = Patient
        fields = [
            "id", "patient_id", "full_name", "first_name", "last_name",
            "age", "gender", "blood_group", "ward", "bed_number",
            "admitted_at", "status", "attending_doctor", "attending_doctor_name",
        ]
        read_only_fields = ["id", "patient_id", "created_at"]


class PatientDetailSerializer(serializers.ModelSerializer):
    """Full serializer including nested vitals and notes."""
    age             = serializers.ReadOnlyField()
    full_name       = serializers.ReadOnlyField()
    attending_doctor_name = serializers.StringRelatedField(source="attending_doctor", read_only=True)
    latest_vitals   = serializers.SerializerMethodField()
    recent_notes    = ClinicalNoteSerializer(source="notes", many=True, read_only=True)

    class Meta:
        model  = Patient
        fields = [
            "id", "patient_id", "full_name", "first_name", "last_name",
            "date_of_birth", "age", "gender", "national_id",
            "phone", "address", "next_of_kin", "nok_phone",
            "blood_group", "allergies", "chronic_conditions",
            "ward", "bed_number", "admitted_at", "discharged_at", "status",
            "attending_doctor", "attending_doctor_name",
            "latest_vitals", "recent_notes",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "patient_id", "created_at", "updated_at"]

    def get_latest_vitals(self, obj):
        latest = obj.vitals.first()   # ordered by -recorded_at
        if latest:
            return VitalSignsSerializer(latest).data
        return None


# ─────────────────────────────────────────────
#  LABORATORY
# ─────────────────────────────────────────────

class LabResultItemSerializer(serializers.ModelSerializer):
    class Meta:
        model  = LabResultItem
        fields = ["id", "parameter", "value", "unit", "reference_low", "reference_high", "flag"]


class LabResultSerializer(serializers.ModelSerializer):
    items           = LabResultItemSerializer(many=True)
    verified_by_name= serializers.StringRelatedField(source="verified_by", read_only=True)

    class Meta:
        model  = LabResult
        fields = [
            "id", "order", "verified_by", "verified_by_name",
            "summary", "is_critical", "reported_at", "verified_at", "items",
        ]
        read_only_fields = ["id", "reported_at"]

    def create(self, validated_data):
        items_data = validated_data.pop("items", [])
        result     = LabResult.objects.create(**validated_data)
        for item in items_data:
            LabResultItem.objects.create(result=result, **item)
        # Mark order as complete
        result.order.status = "complete"
        result.order.completed_at = timezone.now()
        result.order.save()
        return result


class LabOrderSerializer(serializers.ModelSerializer):
    ordered_by_name  = serializers.StringRelatedField(source="ordered_by",  read_only=True)
    processed_by_name= serializers.StringRelatedField(source="processed_by", read_only=True)
    patient_name     = serializers.StringRelatedField(source="patient",      read_only=True)
    result           = LabResultSerializer(read_only=True)

    class Meta:
        model  = LabOrder
        fields = [
            "id", "order_id", "patient", "patient_name",
            "ordered_by", "ordered_by_name",
            "processed_by", "processed_by_name",
            "test_name", "test_code", "sample_type",
            "priority", "clinical_notes", "status",
            "ordered_at", "received_at", "completed_at",
            "result",
        ]
        read_only_fields = ["id", "order_id", "ordered_at"]

    def validate(self, data):
        request = self.context.get("request")
        if request and not data.get("ordered_by"):
            data["ordered_by"] = request.user
        return data


# ─────────────────────────────────────────────
#  PHARMACY
# ─────────────────────────────────────────────

class PrescriptionItemSerializer(serializers.ModelSerializer):
    class Meta:
        model  = PrescriptionItem
        fields = [
            "id", "drug_name", "dose", "route", "frequency",
            "duration", "quantity", "instructions",
        ]


class PrescriptionListSerializer(serializers.ModelSerializer):
    patient_name      = serializers.StringRelatedField(source="patient",       read_only=True)
    prescribed_by_name= serializers.StringRelatedField(source="prescribed_by", read_only=True)

    class Meta:
        model  = Prescription
        fields = [
            "id", "rx_id", "patient", "patient_name",
            "prescribed_by", "prescribed_by_name",
            "status", "diagnosis", "prescribed_at", "dispensed_at",
        ]
        read_only_fields = ["id", "rx_id", "prescribed_at"]


class PrescriptionDetailSerializer(serializers.ModelSerializer):
    items             = PrescriptionItemSerializer(many=True)
    patient_name      = serializers.StringRelatedField(source="patient",       read_only=True)
    prescribed_by_name= serializers.StringRelatedField(source="prescribed_by", read_only=True)
    dispensed_by_name = serializers.StringRelatedField(source="dispensed_by",  read_only=True)

    class Meta:
        model  = Prescription
        fields = [
            "id", "rx_id",
            "patient", "patient_name",
            "prescribed_by", "prescribed_by_name",
            "dispensed_by", "dispensed_by_name",
            "status", "diagnosis", "notes", "flag_reason",
            "prescribed_at", "dispensed_at",
            "items",
        ]
        read_only_fields = ["id", "rx_id", "prescribed_at"]

    def create(self, validated_data):
        items_data = validated_data.pop("items", [])
        request    = self.context.get("request")
        if request and not validated_data.get("prescribed_by"):
            validated_data["prescribed_by"] = request.user
        rx = Prescription.objects.create(**validated_data)
        for item in items_data:
            PrescriptionItem.objects.create(prescription=rx, **item)
        return rx

    def update(self, instance, validated_data):
        items_data = validated_data.pop("items", None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        if items_data is not None:
            instance.items.all().delete()
            for item in items_data:
                PrescriptionItem.objects.create(prescription=instance, **item)
        return instance


class DispenseSerializer(serializers.Serializer):
    """Used by PATCH /prescriptions/{id}/dispense/"""
    notes = serializers.CharField(required=False, allow_blank=True)

    def save(self, prescription, pharmacist):
        prescription.status       = "dispensed"
        prescription.dispensed_by = pharmacist
        prescription.dispensed_at = timezone.now()
        prescription.save()
        return prescription


class FlagSerializer(serializers.Serializer):
    """Used by PATCH /prescriptions/{id}/flag/"""
    reason = serializers.CharField()

    def save(self, prescription):
        prescription.status      = "flagged"
        prescription.flag_reason = self.validated_data["reason"]
        prescription.save()
        return prescription


class DrugInventorySerializer(serializers.ModelSerializer):
    is_low_stock    = serializers.ReadOnlyField()
    updated_by_name = serializers.StringRelatedField(source="updated_by", read_only=True)

    class Meta:
        model  = DrugInventory
        fields = [
            "id", "drug_name", "generic_name", "category",
            "unit", "stock", "reorder_level", "expiry_date",
            "location", "is_low_stock", "updated_at", "updated_by", "updated_by_name",
        ]
        read_only_fields = ["id", "updated_at"]


# ─────────────────────────────────────────────
#  CORE
# ─────────────────────────────────────────────

class AuditLogSerializer(serializers.ModelSerializer):
    user_name = serializers.StringRelatedField(source="user", read_only=True)

    class Meta:
        model  = AuditLog
        fields = [
            "id", "user", "user_name", "action",
            "model_name", "object_id", "object_repr",
            "ip_address", "timestamp", "extra",
        ]
        read_only_fields = fields   # audit log is always read-only via API


class AlertSerializer(serializers.ModelSerializer):
    patient_name    = serializers.StringRelatedField(source="patient",      read_only=True)
    resolved_by_name= serializers.StringRelatedField(source="resolved_by",  read_only=True)

    class Meta:
        model  = Alert
        fields = [
            "id", "patient", "patient_name", "severity",
            "title", "body", "is_resolved",
            "resolved_by", "resolved_by_name",
            "created_at", "resolved_at",
        ]
        read_only_fields = ["id", "created_at"]
