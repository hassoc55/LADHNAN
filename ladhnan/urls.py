# =============================================================
#  Ladhnan Nursing Home — urls.py
#  All API endpoints registered via DRF routers.
# =============================================================

from django.contrib import admin
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from .views import (
    AuthViewSet,
    StaffViewSet,
    PatientViewSet,
    LabOrderViewSet,
    PrescriptionViewSet,
    DrugInventoryViewSet,
    AlertViewSet,
    AuditLogViewSet,
)

router = DefaultRouter()
router.register(r"auth",       AuthViewSet,          basename="auth")
router.register(r"staff",      StaffViewSet,         basename="staff")
router.register(r"patients",   PatientViewSet,       basename="patient")
router.register(r"lab-orders", LabOrderViewSet,      basename="laborder")
router.register(r"prescriptions", PrescriptionViewSet, basename="prescription")
router.register(r"inventory",  DrugInventoryViewSet, basename="inventory")
router.register(r"alerts",     AlertViewSet,         basename="alert")
router.register(r"audit-logs", AuditLogViewSet,      basename="auditlog")

urlpatterns = [
    path("admin/",          admin.site.urls),
    path("api/",            include(router.urls)),
    path("api/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
]

# =============================================================
#  FULL ENDPOINT REFERENCE
# =============================================================
#
#  AUTH
#    POST   /api/auth/login/          → { access, refresh, user }
#    POST   /api/auth/logout/         → blacklist refresh token
#    GET    /api/auth/me/             → current user profile
#    POST   /api/token/refresh/       → get new access token
#
#  STAFF
#    GET    /api/staff/               → list all staff
#    POST   /api/staff/               → create staff (admin only)
#    GET    /api/staff/{id}/          → staff detail
#    PATCH  /api/staff/{id}/          → update staff
#    DELETE /api/staff/{id}/          → deactivate staff
#
#  PATIENTS
#    GET    /api/patients/            → list  ?ward= ?status= ?search=
#    POST   /api/patients/            → register new patient
#    GET    /api/patients/{id}/       → full patient detail + latest vitals + notes
#    PATCH  /api/patients/{id}/       → update patient record
#    GET    /api/patients/{id}/vitals/ → vitals history
#    POST   /api/patients/{id}/vitals/ → record new vitals (auto-alerts if critical)
#    GET    /api/patients/{id}/notes/  → clinical notes
#    POST   /api/patients/{id}/notes/  → write SOAP note
#    PATCH  /api/patients/{id}/discharge/ → discharge patient
#
#  LABORATORY
#    GET    /api/lab-orders/          → list  ?priority= ?status=
#    POST   /api/lab-orders/          → place order (clinician only)
#    GET    /api/lab-orders/{id}/     → order detail + result
#    PATCH  /api/lab-orders/{id}/receive/       → mark sample received (lab tech)
#    POST   /api/lab-orders/{id}/result/        → submit result (lab tech)
#    PATCH  /api/lab-orders/{id}/verify/        → verify & release result (lab tech)
#
#  PHARMACY
#    GET    /api/prescriptions/       → list  ?status= ?search=
#    POST   /api/prescriptions/       → write prescription (clinician only)
#    GET    /api/prescriptions/{id}/  → full detail with drug items
#    PATCH  /api/prescriptions/{id}/dispense/  → dispense (pharmacist only)
#    PATCH  /api/prescriptions/{id}/flag/      → flag for review (pharmacist only)
#
#  INVENTORY
#    GET    /api/inventory/           → drug stock list  ?low_stock=true
#    POST   /api/inventory/           → add drug
#    PATCH  /api/inventory/{id}/      → adjust stock
#
#  ALERTS
#    GET    /api/alerts/              → all alerts  ?unresolved=true
#    PATCH  /api/alerts/{id}/resolve/ → mark resolved
#
#  AUDIT LOGS  (read-only)
#    GET    /api/audit-logs/          → ?user= ?model=
# =============================================================
