from pathlib import Path

from django.utils.text import get_valid_filename
from rest_framework import status
from rest_framework.decorators import api_view, parser_classes
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from . import services
from .models import AuditEvent, Claim


def feedback_dict(d) -> dict | None:
    """Outcome for a decision, or None if none recorded yet."""
    if not hasattr(d, "feedback"):
        return None
    o = d.feedback
    return {"predicted": d.predicted_outcome, "actual": o.actual, "correct": o.correct, "note": o.note,
            "causes": o.causes, "trust_updates": o.trust_updates, "event_hash": o.event_hash,
            "created": o.created}


def claim_summary(c: Claim) -> dict:
    d = c.decisions.first()
    fb = d.feedback if d is not None and hasattr(d, "feedback") else None
    return {
        "claim_id": c.claim_id, "title": c.title, "created_at": c.created_at,
        "documents": c.documents.count(),
        "decision": d.decision if d else None,
        "confidence": d.confidence if d else None,
        "outcome": fb.actual if fb else None,
        "correct": fb.correct if fb else None,
    }


def claim_detail(c: Claim) -> dict:
    out = claim_summary(c)
    out["documents"] = [{"name": x.name, "kind": x.kind, "chars": len(x.text)} for x in c.documents.all()]
    d = c.decisions.first()
    out["latest"] = {"id": d.id, "decision": d.decision, "confidence": d.confidence, "outcome": d.outcome,
                     "predicted_outcome": d.predicted_outcome, "event_hash": d.event_hash,
                     "created_at": d.created_at, "trace": d.trace, "feedback": feedback_dict(d)} if d else None
    return out


@api_view(["GET", "POST"])
@parser_classes([MultiPartParser, FormParser, JSONParser])
def claims(request):
    if request.method == "GET":
        return Response([claim_summary(c) for c in Claim.objects.order_by("-id")])

    claim_id = (request.data.get("claim_id") or "").strip() or f"CLM-{Claim.objects.count() + 1001}"
    claim, _ = Claim.objects.get_or_create(claim_id=claim_id)
    claim.title = request.data.get("title", claim.title)
    claim.save()

    for f in request.FILES.getlist("files"):
        name = get_valid_filename(f.name)
        tmp = Path(f.name)
        if tmp.suffix.lower() == ".pdf":
            from pypdf import PdfReader
            text = "\n".join((p.extract_text() or "") for p in PdfReader(f).pages)
        else:
            text = f.read().decode("utf-8", errors="ignore")
        if text.strip():
            claim.documents.update_or_create(name=name, defaults={"text": text})

    # also allow pasting text: {"documents": [{"name": "...", "text": "..."}]} (JSON requests)
    if isinstance(request.data, dict):
        for d in request.data.get("documents", []) or []:
            if d.get("name") and d.get("text"):
                claim.documents.update_or_create(name=d["name"], defaults={"text": d["text"]})

    return Response(claim_detail(claim), status=status.HTTP_201_CREATED)


@api_view(["GET", "DELETE"])
def claim_one(request, claim_id):
    try:
        claim = Claim.objects.get(claim_id=claim_id)
    except Claim.DoesNotExist:
        return Response({"error": "claim not found"}, status=404)
    if request.method == "DELETE":
        claim.delete()
        return Response(status=204)
    return Response(claim_detail(claim))


@api_view(["POST"])
def analyze(request, claim_id):
    try:
        claim = Claim.objects.get(claim_id=claim_id)
    except Claim.DoesNotExist:
        return Response({"error": "claim not found"}, status=404)
    if not claim.documents.exists():
        return Response({"error": "upload at least one document first"}, status=400)
    try:
        services.analyze(claim)
    except ValueError as e:
        return Response({"error": str(e)}, status=409)
    except Exception as e:  # noqa: BLE001
        msg = str(e)
        if "tool_use_failed" in msg or "parse tool call" in msg:
            msg = "The AI's answer came back cut off or malformed, even after retries. Please press Run audit again."
        elif "rate_limit" in msg or "429" in msg:
            msg = "Groq's free-tier rate limit was hit. Wait about a minute and try again."
        return Response({"error": msg[:400]}, status=502)
    return Response(claim_detail(claim))


@api_view(["POST"])
def claim_outcome(request, claim_id):
    try:
        claim = Claim.objects.get(claim_id=claim_id)
    except Claim.DoesNotExist:
        return Response({"error": "claim not found"}, status=404)
    try:
        services.record_outcome(claim, request.data.get("actual", ""), request.data.get("note", ""))
    except ValueError as e:
        return Response({"error": str(e)}, status=400)
    return Response(claim_detail(claim))


@api_view(["GET"])
def feedback(request):
    return Response(services.feedback_summary())


@api_view(["GET"])
def audit_verify(request):
    return Response(services.verify_chain())


@api_view(["GET"])
def audit_events(request):
    return Response([{"id": e.id, "kind": e.kind, "ts": e.ts, "hash": e.hash, "prev_hash": e.prev_hash,
                      "claim_id": e.payload.get("claim_id"),
                      "decision": e.payload.get("decision") or e.payload.get("actual")}
                     for e in AuditEvent.objects.order_by("id")])