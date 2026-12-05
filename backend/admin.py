from django.contrib import admin

from .audit.models import AuditEvent, CalibrationBin, Claim, Decision, SourceTrust

for m in (Claim, Decision, AuditEvent, SourceTrust, CalibrationBin):
    admin.site.register(m)
