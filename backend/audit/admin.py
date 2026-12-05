from django.contrib import admin

from .models import AuditEvent, CalibrationBin, Claim, Decision, Document, SourceTrust

for m in (Claim, Document, Decision, AuditEvent, SourceTrust, CalibrationBin):
    admin.site.register(m)