"""
Run after first deploy:
  python manage.py seed_data

Creates:
  - One superuser / admin account
  - Sample staff for each role
  - 3 demo patients so the dashboard isn't empty on day 1
"""

from django.core.management.base import BaseCommand
from django.utils import timezone
from ladhnan.models import Staff, Patient, Alert


class Command(BaseCommand):
    help = "Seed initial admin user and demo data"

    def handle(self, *args, **options):

        # ── Admin ──────────────────────────────────────────────
        if not Staff.objects.filter(email="admin@ladhnan.ke").exists():
            Staff.objects.create_superuser(
                email      = "admin@ladhnan.ke",
                password   = "Ladhnan@2025!",
                first_name = "System",
                last_name  = "Admin",
                role       = "admin",
                department = "Administration",
            )
            self.stdout.write(self.style.SUCCESS("✓ Admin: admin@ladhnan.ke / Ladhnan@2025!"))
        else:
            self.stdout.write("  Admin already exists, skipping.")

        # ── Clinician ──────────────────────────────────────────
        if not Staff.objects.filter(email="doctor@ladhnan.ke").exists():
            Staff.objects.create_user(
                email      = "doctor@ladhnan.ke",
                password   = "Ladhnan@2025!",
                first_name = "Dr. Jane",
                last_name  = "Doe",
                role       = "clinician",
                department = "General Medicine",
                license_no = "KE-KMPDC-1001",
            )
            self.stdout.write(self.style.SUCCESS("✓ Clinician: doctor@ladhnan.ke"))

        # ── Lab Tech ───────────────────────────────────────────
        if not Staff.objects.filter(email="lab@ladhnan.ke").exists():
            Staff.objects.create_user(
                email      = "lab@ladhnan.ke",
                password   = "Ladhnan@2025!",
                first_name = "Mike",
                last_name  = "Otieno",
                role       = "labtech",
                department = "Laboratory",
                license_no = "KE-LAB-2021",
            )
            self.stdout.write(self.style.SUCCESS("✓ Lab Tech: lab@ladhnan.ke"))

        # ── Pharmacist ─────────────────────────────────────────
        if not Staff.objects.filter(email="pharmacy@ladhnan.ke").exists():
            Staff.objects.create_user(
                email      = "pharmacy@ladhnan.ke",
                password   = "Ladhnan@2025!",
                first_name = "Sarah",
                last_name  = "Kamau",
                role       = "pharmacist",
                department = "Pharmacy",
                license_no = "KE-PPB-3344",
            )
            self.stdout.write(self.style.SUCCESS("✓ Pharmacist: pharmacy@ladhnan.ke"))

        # ── Demo Patients ──────────────────────────────────────
        doctor = Staff.objects.filter(role="clinician").first()
        demo_patients = [
            dict(first_name="James",  last_name="Mwangi",  date_of_birth="1971-03-14",
                 gender="M", blood_group="O+", ward="ward_a", bed_number="A3",
                 status="stable", chronic_conditions="Hypertension, T2DM",
                 admitted_at=timezone.now()),
            dict(first_name="Amina",  last_name="Hassan",  date_of_birth="1987-07-22",
                 gender="F", blood_group="B+", ward="ward_b", bed_number="B1",
                 status="critical", chronic_conditions="Malaria (Severe)",
                 admitted_at=timezone.now()),
            dict(first_name="Grace",  last_name="Njoroge", date_of_birth="1996-11-05",
                 gender="F", blood_group="AB+", ward="maternity", bed_number="M2",
                 status="stable", chronic_conditions="Antenatal (36 wks)",
                 admitted_at=timezone.now()),
        ]
        for p in demo_patients:
            if not Patient.objects.filter(first_name=p["first_name"], last_name=p["last_name"]).exists():
                Patient.objects.create(attending_doctor=doctor, **p)
                self.stdout.write(self.style.SUCCESS(f"✓ Patient: {p['first_name']} {p['last_name']}"))

        # ── Demo Alert ─────────────────────────────────────────
        if not Alert.objects.exists():
            patient = Patient.objects.filter(status="critical").first()
            if patient:
                Alert.objects.create(
                    patient  = patient,
                    severity = "critical",
                    title    = f"Critical vitals — {patient.full_name}",
                    body     = "BP 185/110, SpO₂ 93%. Immediate review required.",
                )
                self.stdout.write(self.style.SUCCESS("✓ Demo alert created"))

        self.stdout.write(self.style.SUCCESS("\n🏥 Ladhnan seeded. Visit /admin to get started."))
        self.stdout.write("   All demo passwords: Ladhnan@2025!")
