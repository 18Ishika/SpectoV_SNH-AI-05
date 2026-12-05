from django.urls import path

from . import views

urlpatterns = [
    path("claims/", views.claims),
    path("claims/<str:claim_id>/", views.claim_one),
    path("claims/<str:claim_id>/analyze/", views.analyze),
    path("audit/verify/", views.audit_verify),
    path("audit/events/", views.audit_events),
    path("claims/<str:claim_id>/outcome/", views.claim_outcome),
    path("feedback/", views.feedback),
]