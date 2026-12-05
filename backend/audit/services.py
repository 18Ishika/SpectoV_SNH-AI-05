"""Glue between Django (DB), the AI extractor and the engine."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from django.db import transaction

from . import engine
from .models import AuditEvent, CalibrationBin, Claim, Decision, Document, Outcome, SourceTrust

SIGN = {"APPROVE": "VALID", "DENY": "INVALID"}


def load_trust() -> dict:
    return {t.source: [t.alpha, t.beta] for t in SourceTrust.objects.all()}


def load_calib() -> dict:
    return {str(c.bin): [c.correct, c.n] for c in CalibrationBin.objects.all()}


@transaction.atomic
def append_event(kind: str, payload: dict) -> AuditEvent:
    last = AuditEvent.objects.select_for_update().order_by("-id").first()
    prev = last.hash if last else "GENESIS"
    ts = datetime.now(timezone.utc).isoformat()
    payload = json.loads(engine.canon(payload))
    h = engine.sha({"kind": kind, "payload": payload, "ts": ts, "prev_hash": prev})
    return AuditEvent.objects.create(kind=kind, payload=payload, ts=ts, prev_hash=prev, hash=h)


def verify_chain() -> dict:
    prev, n = "GENESIS", 0
    for e in AuditEvent.objects.order_by("id"):
        h = engine.sha({"kind": e.kind, "payload": e.payload, "ts": e.ts, "prev_hash": e.prev_hash})
        if e.prev_hash != prev or h != e.hash:
            return {"ok": False, "broken_at_event": e.id, "checked": n}
        prev, n = e.hash, n + 1
    return {"ok": True, "broken_at_event": None, "checked": n}


def read_file(path: Path) -> str:
    if path.suffix.lower() == ".pdf":
        from pypdf import PdfReader
        return "\n".join((p.extract_text() or "") for p in PdfReader(str(path)).pages)
    return path.read_text(encoding="utf-8", errors="ignore")


@transaction.atomic
def analyze(claim: Claim, extraction: dict | None = None) -> Decision:
    """Run the AI extractor on the claim's documents (or use a ready-made extraction), then decide."""
    prev = claim.decisions.first()   # latest (ordering is -id)
    if prev is not None and hasattr(prev, "feedback"):
        raise ValueError("An outcome is already recorded for this claim. Re-running would double-count the learning; "
                         "upload the documents under a new claim ID to test again.")

    docs = [{"name": d.name, "text": d.text} for d in claim.documents.all()]
    if extraction is None:
        from .extract import extract
        extraction = extract(docs)

    # kind of each document comes from the AI; starting trust comes from its authority guess, then it is learned
    kind_by_doc = {s["doc"]: s["kind"] for s in extraction["sources"]}
    for s in extraction["sources"]:
        SourceTrust.objects.get_or_create(
            source=s["kind"], defaults=dict(zip(("alpha", "beta"), engine.prior_from_authority(s["authority"]))))
    docs = [{**d, "kind": kind_by_doc.get(d["name"], "unknown")} for d in docs]
    for d in claim.documents.all():
        d.kind = kind_by_doc.get(d.name, "unknown")
        d.save(update_fields=["kind"])

    trace = engine.decide(extraction, docs, trust=load_trust(), calib=load_calib(), claim_id=claim.claim_id)
    trace["extraction_raw"] = extraction              # keep what the AI said, for the audit trail
    trace["run"] = claim.decisions.count() + 1        # a re-run is a NEW sealed event that points at the one it replaces
    trace["supersedes"] = prev.event_hash if prev else None
    ev = append_event("DECISION", trace)
    return Decision.objects.create(
        claim=claim, decision=trace["decision"], confidence=trace["confidence"]["final"],
        predicted_outcome=trace["predicted_outcome"], trace=trace, event_hash=ev.hash)


def _who(e: dict) -> str:
    return f' ({e["speaker"]})' if e.get("speaker") else ""


def _ref(e: dict) -> dict:
    return {"evidence_id": e["id"], "doc": e["doc"], "speaker": e.get("speaker") or None, "kind": e["kind"],
            "topic": e["topic"], "value": e["value"], "supports": e["supports"]}


def attribute_errors(trace: dict, actual: str) -> list[dict]:
    """Why did the engine get it wrong? Rule-based, each cause points at the specific evidence item and source."""
    causes = []
    ev = [e for e in trace["evidence"] if e["role"] != "reference"]

    wrong = [e for e in ev if e["role"] in ("winner", "corroborating")
             and e["supports"] != "NEUTRAL" and SIGN[e["supports"]] != actual]
    for e in sorted(wrong, key=lambda e: -e["weight"])[:3]:
        causes.append({"cause": "source_over_weighted", **_ref(e),
                       "detail": f'{e["doc"]}{_who(e)} (trust {e["source_trust"]:.2f}) pushed {e["supports"]} on '
                                 f'{e["topic"]} = {e["value"]}, but the outcome was {actual}'})
    for e in ev:
        if e["supports"] == "NEUTRAL" or SIGN[e["supports"]] != actual:
            continue
        if e["role"] == "dissenting":
            causes.append({"cause": "right_evidence_overruled", **_ref(e),
                           "detail": f'{e["doc"]}{_who(e)} said {e["topic"]} = {e["value"]} (pointed {e["supports"]}, correct) '
                                     f'but lost the conflict'})
        elif not e["verified"]:
            causes.append({"cause": "extraction_error", **_ref(e),
                           "detail": f'{e["doc"]}{_who(e)}: quote for {e["topic"]} was not found, so correct evidence was excluded'})
    if trace["decision_basis"].startswith("policy:"):
        causes.append({"cause": "policy_or_extraction_error", "detail": trace["decision_basis"]})
    for m in trace["missing"]:
        if m["could_change_decision"]:
            causes.append({"cause": "missing_info", "detail": f'not available at decision time: {m["info"]}'})
    return causes or [{"cause": "no_clear_cause", "detail": "evidence looked consistent; likely inherent noise"}]


@transaction.atomic
def record_outcome(claim: Claim, actual: str, note: str = "") -> Outcome:
    actual = actual.upper()
    if actual not in ("VALID", "INVALID"):
        raise ValueError("actual must be VALID or INVALID")
    dec = Decision.objects.filter(claim=claim).order_by("-id").first()
    if dec is None:
        raise ValueError("claim has no decision yet")
    if Outcome.objects.filter(decision=dec).exists():
        raise ValueError("outcome already recorded for this decision")

    trace = dec.trace
    pred = dec.predicted_outcome
    correct = None if pred is None else pred == actual

    # 1) trust: judge each verified, opinionated evidence item once, then apply ONE net update per source kind
    seen, per_kind = set(), {}
    for e in trace["evidence"]:
        if not e["verified"] or e["supports"] == "NEUTRAL" or e["role"] not in ("winner", "corroborating", "dissenting"):
            continue
        key = (e["doc"], engine.norm(e.get("speaker") or ""), e["topic"], engine.norm(e["value"]), e["supports"])
        if key in seen:
            continue
        seen.add(key)
        per_kind.setdefault(e["kind"], []).append({
            **{k: v for k, v in _ref(e).items() if k != "kind"}, "right": SIGN[e["supports"]] == actual})

    updates = []
    for kind, items in per_kind.items():
        t = SourceTrust.objects.select_for_update().filter(source=kind).first()
        if not t:
            continue
        r = sum(1 for i in items if i["right"])
        w = len(items) - r
        before = t.alpha / (t.alpha + t.beta)
        t.alpha += r
        t.beta += w
        t.save()
        updates.append({"kind": kind, "right": r, "wrong": w, "trust_before": round(before, 4),
                        "trust_after": round(t.alpha / (t.alpha + t.beta), 4), "items": items})

    # 2) calibration (only when the engine made a call)
    if correct is not None:
        b = min(int(trace["confidence"]["raw"] * 10), 9)
        cb, _ = CalibrationBin.objects.get_or_create(bin=b, defaults={"correct": 0, "n": 0})
        cb.n += 1
        cb.correct += int(correct)
        cb.save()

    # 3) error attribution (only when wrong)
    causes = attribute_errors(trace, actual) if correct is False else []

    # 4) seal: one OUTCOME event, then one TRUST_UPDATE event per source kind (same chain)
    payload = {"claim_id": claim.claim_id, "decision_event": dec.event_hash, "predicted": pred,
               "actual": actual, "correct": correct, "confidence": dec.confidence,
               "causes": causes, "trust_update_kinds": [u["kind"] for u in updates], "note": note}
    ev = append_event("OUTCOME", payload)
    for u in updates:
        append_event("TRUST_UPDATE", {"claim_id": claim.claim_id, "outcome_event": ev.hash, "source_kind": u["kind"],
                                      "right": u["right"], "wrong": u["wrong"], "trust_before": u["trust_before"],
                                      "trust_after": u["trust_after"], "items": u["items"]})

    out = Outcome.objects.create(decision=dec, actual=actual, note=note, correct=correct,
                                 causes=causes, trust_updates=updates, event_hash=ev.hash)
    dec.outcome = actual                    # keeps Decision.outcome in sync
    dec.save(update_fields=["outcome"])
    return out


def feedback_summary() -> dict:
    outs = list(Outcome.objects.select_related("decision__claim").order_by("-id"))
    judged = [o for o in outs if o.correct is not None]
    return {
        "total_outcomes": len(outs),
        "accuracy": round(sum(o.correct for o in judged) / len(judged), 4) if judged else None,
        "trust": {t.source: round(t.alpha / (t.alpha + t.beta), 4) for t in SourceTrust.objects.all()},
        "calibration": [{"bin": c.bin, "n": c.n, "correct": c.correct} for c in CalibrationBin.objects.order_by("bin")],
        "recent": [{"claim_id": o.decision.claim.claim_id, "predicted": o.decision.predicted_outcome,
                    "actual": o.actual, "correct": o.correct, "confidence": o.decision.confidence,
                    "causes": o.causes, "trust_updates": o.trust_updates, "note": o.note}
                   for o in outs[:20]],
    }