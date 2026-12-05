from django.db import models


class Claim(models.Model):
    claim_id = models.CharField(max_length=40, unique=True)
    title = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.claim_id


class Document(models.Model):
    claim = models.ForeignKey(Claim, on_delete=models.CASCADE, related_name="documents")
    name = models.CharField(max_length=200)
    kind = models.CharField(max_length=60, blank=True)   # filled in by the AI (policy, police_report, ...)
    text = models.TextField()


class Decision(models.Model):
    claim = models.ForeignKey(Claim, on_delete=models.CASCADE, related_name="decisions")
    decision = models.CharField(max_length=20)           # APPROVE / DENY / ESCALATE
    confidence = models.FloatField()
    predicted_outcome = models.CharField(max_length=20, null=True, blank=True)  # VALID / INVALID
    trace = models.JSONField()                           # full machine-readable audit trace
    event_hash = models.CharField(max_length=64)         # link into the hash chain
    outcome = models.CharField(max_length=20, null=True, blank=True)  # filled later (feedback step)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]


class AuditEvent(models.Model):
    """Append-only, hash-chained. Each row stores the previous row's hash."""
    kind = models.CharField(max_length=20)
    payload = models.JSONField()
    ts = models.CharField(max_length=40)
    prev_hash = models.CharField(max_length=64)
    hash = models.CharField(max_length=64)

    class Meta:
        ordering = ["id"]


class SourceTrust(models.Model):
    """Learned trust per document kind: Beta(alpha, beta)."""
    source = models.CharField(max_length=60, unique=True)
    alpha = models.FloatField()
    beta = models.FloatField()


class CalibrationBin(models.Model):
    bin = models.IntegerField(unique=True)
    correct = models.IntegerField(default=0)
    n = models.IntegerField(default=0)

class Outcome(models.Model):
    decision = models.OneToOneField(Decision, on_delete=models.CASCADE, related_name="feedback")
    actual = models.CharField(max_length=10)            # VALID | INVALID
    note = models.TextField(blank=True)
    correct = models.BooleanField(null=True)            # null if the engine escalated
    causes = models.JSONField(default=list)             # error attribution
    trust_updates = models.JSONField(default=list)
    event_hash = models.CharField(max_length=64)
    created = models.DateTimeField(auto_now_add=True)