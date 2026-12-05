"""TrustChain engine (generic, no hardcoded domain rules).

The AI extracts facts from documents. This file does the trustworthy part, in plain Python:
  1. check every quote really exists in the document   (kills hallucinated evidence)
  2. weigh each fact by how much we trust its source
  3. spot conflicts between sources (dates/times/amounts compared like with like)
  4. apply policy rules (found in the uploaded policy)
  5. compute confidence
  6. return one JSON trace + a graph for the UI
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import uuid

DECISION_T = 0.20          # |score| above this => APPROVE / DENY, else ESCALATE
CONF_FLOOR = 0.60          # below this the system hands the case to a human
CALIB_K = 8
TRUST_PSEUDO = 6           # strength of the starting trust belief
CONFLICT_MARGIN = 0.15     # material conflict whose winner leads by less than this is UNRESOLVED -> manual review
MAX_CRITICAL_MISSING = 0   # more decision-critical gaps than this blocks auto-APPROVE (never causes DENY)


def canon(o) -> str:
    return json.dumps(o, sort_keys=True, separators=(",", ":"), default=str)


def sha(o) -> str:
    return hashlib.sha256(canon(o).encode()).hexdigest()


def norm(s) -> str:
    return re.sub(r"\s+", " ", str(s)).strip().lower()


# ---------- value parsing: numbers, dates, times ----------
_NUM = re.compile(r"[^\d\-]{0,8}(-?\d[\d,]*(?:\.\d+)?)\s*[a-zA-Z%]{0,4}")
_MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
_DATE_ISO = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_DATE_DMY = re.compile(r"\b(\d{1,2})[-/ .]([A-Za-z]{3,9}|\d{1,2})[-/ .,]+(\d{4})\b")
_TIME = re.compile(r"(?<!\d)(\d{1,2}):(\d{2})\s*(am|pm)?", re.I)


def parse_num(v):
    m = _NUM.fullmatch(str(v).strip())
    return float(m.group(1).replace(",", "")) if m else None


def parse_when(v):
    """-> (ISO date or None, 'HH:MM' or None). Normalises '18-Nov-2026', '18/11/2026', '6:40 PM', '18:40'."""
    s = str(v)
    d = t = None
    m = _DATE_ISO.search(s)
    if m:
        d = f"{m[1]}-{m[2]}-{m[3]}"
    else:
        m = _DATE_DMY.search(s)
        if m:
            raw = m[2]
            mon = int(raw) if raw.isdigit() else _MONTHS.get(raw.lower()[:3])
            if mon and 1 <= mon <= 12 and 1 <= int(m[1]) <= 31:
                d = f"{m[3]}-{mon:02d}-{int(m[1]):02d}"
    m = _TIME.search(s)
    if m:
        h, mi, ap = int(m[1]), int(m[2]), (m[3] or "").lower()
        if ap == "pm" and h < 12:
            h += 12
        if ap == "am" and h == 12:
            h = 0
        if 0 <= h < 24 and mi < 60:
            t = f"{h:02d}:{mi:02d}"
    return d, t


def vtype(v) -> str:
    d, t = parse_when(v)
    if d and t:
        return "datetime"
    if d:
        return "date"
    if t:
        return "time"
    return "number" if parse_num(v) is not None else "text"


def same_value(a, b) -> bool:
    wa, wb = parse_when(a), parse_when(b)
    if any(wa) and any(wb):
        return wa == wb
    x, y = parse_num(a), parse_num(b)
    if x is not None and y is not None:
        return abs(x - y) <= 0.15 * max(abs(x), abs(y), 1e-9)
    return norm(a) == norm(b)


def voice(e: dict) -> str:
    """Who is speaking. Facts with no named speaker are the document's own voice."""
    return norm(e.get("speaker") or "") or "doc:" + e["doc"]


def _mass(cluster: list[dict]) -> float:
    """Support for a value = one vote per independent voice (the same person repeating themselves is not corroboration)."""
    best: dict[str, float] = {}
    for e in cluster:
        best[voice(e)] = max(best.get(voice(e), 0.0), e["weight"])
    return sum(best.values())


def prior_from_authority(authority: int) -> list[float]:
    """AI suggests how authoritative a document kind is (1-5). Becomes the starting trust, then it is learned."""
    m = 0.35 + 0.12 * max(1, min(5, int(authority)))
    return [round(TRUST_PSEUDO * m, 3), round(TRUST_PSEUDO * (1 - m), 3)]


def trust_of(kind: str, trust: dict) -> float:
    a, b = trust.get(kind, [3, 3])
    return a / (a + b)


def calibrate(raw: float, calib: dict | None) -> float:
    c, n = (calib or {}).get(str(min(int(raw * 10), 9)), [0, 0])
    return (c + CALIB_K * raw) / (n + CALIB_K)


def decide(extraction: dict, docs: list[dict], trust: dict, calib: dict | None = None,
           claim_id: str | None = None) -> dict:
    """
    extraction: {facts:[{topic,value,doc,quote,supports,strength,speaker,scope}], missing:[...], policy_rules:[...]}
    docs:       [{name, kind, text}]
    trust:      {kind: [alpha, beta]}
    """
    claim_id = claim_id or uuid.uuid4().hex[:8]
    texts = {d["name"]: norm(d["text"]) for d in docs}
    kinds = {d["name"]: d["kind"] for d in docs}

    def quote_ok(doc, quote):
        q = norm(quote)
        if not q:
            return False
        pool = [texts[doc]] if doc in texts else list(texts.values())
        return any(q in t for t in pool)

    # 1) evidence + quote verification ---------------------------------------
    ev = []
    for i, f in enumerate(extraction.get("facts", [])):
        ok = quote_ok(f["doc"], f["quote"])
        kind = kinds.get(f["doc"], "unknown")
        tr = trust_of(kind, trust)
        strength = max(1, min(5, int(f.get("strength", 3))))
        speaker = (f.get("speaker") or "").strip()
        ev.append({"id": f"e{i + 1}", "topic": f["topic"], "value": f["value"], "doc": f["doc"], "kind": kind,
                   "speaker": speaker, "scope": f.get("scope") or "n/a", "vtype": vtype(f["value"]),
                   "quote": f["quote"], "supports": f["supports"], "strength": strength,
                   "verified": ok, "source_trust": round(tr, 4),
                   "weight": round(tr * strength / 5, 4) if ok else 0.0,
                   "value_hash": sha([f["topic"], f["value"], f["doc"], speaker])[:12],
                   "role": "reference" if kind == "policy" else "unverified" if not ok else "ignored"})
        if kind == "policy":   # the policy is a rulebook, not evidence about this claim
            ev[-1]["weight"] = 0.0

    # 2) group like with like -> conflicts -----------------------------------
    # a date is never compared with a time, and a total never with a line item
    groups: dict[tuple, list[dict]] = {}
    for e in ev:
        if e["verified"] and e["role"] != "reference":
            key = (e["topic"], e["vtype"], "component" if e["scope"] == "line_item" else "main")
            groups.setdefault(key, []).append(e)

    conflicts, scoring = [], []
    for (topic, _vt, _sc), evs in groups.items():
        clusters: list[list[dict]] = []
        for e in sorted(evs, key=lambda e: -e["weight"]):
            for c in clusters:
                if same_value(e["value"], c[0]["value"]):
                    c.append(e)
                    break
            else:
                clusters.append([e])
        clusters.sort(key=_mass, reverse=True)
        cluster, rest = clusters[0], clusters[1:]
        win = cluster[0]
        win["role"] = "winner"
        for e in cluster[1:]:
            e["role"] = "corroborating"
        losers = [e for c in rest for e in c]
        for e in losers:
            e["role"] = "dissenting"
        scoring += cluster
        if losers:
            top, second = _mass(cluster), max(_mass(c) for c in rest)
            margin = (top - second) / ((top + second) or 1.0)
            material = any(e["supports"] != "NEUTRAL" for e in evs)
            unresolved = material and margin < CONFLICT_MARGIN
            mass = sum(e["weight"] for e in losers) / (sum(e["weight"] for e in evs) or 1.0)
            conflicts.append({
                "topic": topic,
                "resolution": "unresolved: sources evenly matched" if unresolved else "most trusted source wins",
                "winner": {"evidence_id": win["id"], "doc": win["doc"], "speaker": win["speaker"], "value": win["value"]},
                "alternatives": [{"evidence_id": e["id"], "doc": e["doc"], "speaker": e["speaker"], "value": e["value"]}
                                 for e in losers],
                "loser_mass": round(mass, 4), "margin": round(margin, 4),
                "material": material, "unresolved": unresolved})

    # 3) score ---------------------------------------------------------------
    sign = {"APPROVE": 1, "DENY": -1, "NEUTRAL": 0}
    voters = [e for e in scoring if sign.get(e["supports"], 0) != 0]
    tw = sum(e["weight"] for e in voters)
    score = sum(e["weight"] * sign[e["supports"]] for e in voters) / tw if tw else 0.0
    for e in voters:
        e["contribution"] = round(e["weight"] * sign[e["supports"]] / tw, 4)
    model_decision = "APPROVE" if score >= DECISION_T else "DENY" if score <= -DECISION_T else "ESCALATE"
    if not voters:
        model_decision = "ESCALATE"

    # 4) policy rules (must be backed by a real quote) ------------------------
    policies = []
    for p in extraction.get("policy_rules", []):
        grounded = quote_ok(p.get("doc", ""), p.get("quote", ""))
        policies.append({"clause": p["clause"], "rule": p["rule"], "effect": p["effect"], "why": p.get("why", ""),
                         "quote": p.get("quote", ""), "grounded": grounded,
                         "triggered": bool(p.get("violated", p.get("triggered"))) and grounded})

    # 5) missing info --------------------------------------------------------
    missing = [{"info": m["info"], "why_it_matters": m.get("why_it_matters", ""),
                "could_change_decision": bool(m.get("could_change_decision"))} for m in extraction.get("missing", [])]
    important = sum(1 for m in missing if m["could_change_decision"])

    # 6) confidence ----------------------------------------------------------
    base = 0.5 + 0.5 * math.tanh(2.5 * abs(score))
    conflict_pen = min(0.5, sum(c["loser_mass"] for c in conflicts) * 0.6)
    missing_pen = min(0.3, 0.1 * important)
    mean_trust = (sum(e["weight"] / max(e["strength"] / 5, 1e-9) for e in voters) / len(voters)) if voters else 0.5
    claim_ev = [e for e in ev if e["role"] != "reference"]
    unverified_share = sum(1 for e in claim_ev if not e["verified"]) / len(claim_ev) if claim_ev else 0.0
    shrink = (1 - conflict_pen) * (1 - missing_pen) * (0.4 + 0.6 * mean_trust) * (1 - 0.3 * unverified_share)
    raw = 0.5 + (base - 0.5) * shrink
    calibrated = calibrate(raw, calib)

    # 7) final decision -------------------------------------------------------
    # policy status (is a clause broken?) is separate from the approval decision (is this claim payable?)
    trig = [p for p in policies if p["triggered"]]
    unresolved = [c for c in conflicts if c["unresolved"]]
    final, basis = model_decision, "evidence"
    if trig:
        pick = next((p for p in trig if p["effect"] == "DENY"), trig[0])
        final, basis = pick["effect"], "policy:" + pick["clause"]
        # The AI judged the policy; if that judgement fights strong evidence, a human must look. Never auto-deny on it.
        if final == "DENY" and model_decision == "APPROVE":
            final, basis = "ESCALATE", "policy_vs_evidence_conflict:" + pick["clause"]
    if unresolved:   # sources disagree on something that matters and none clearly outweighs the other
        final, basis = "ESCALATE", "unresolved_conflict:" + unresolved[0]["topic"]
    elif final == "APPROVE" and important > MAX_CRITICAL_MISSING:   # missing evidence blocks APPROVE, never causes DENY
        final, basis = "ESCALATE", "missing_evidence"
    elif basis == "evidence" and final != "ESCALATE" and calibrated < CONF_FLOOR:
        final, basis = "ESCALATE", "low_confidence"
    confidence = 0.9 if basis.startswith("policy:") and final == "DENY" else calibrated

    trace = {
        "claim_id": claim_id, "evidence": ev, "conflicts": conflicts, "policies": policies, "missing": missing,
        "score": round(score, 4), "model_decision": model_decision, "decision": final, "decision_basis": basis,
        "policy_status": "VIOLATED" if trig else "COMPLIED" if policies else "NONE",
        "unresolved_conflicts": [c["topic"] for c in unresolved],
        "confidence": {"raw": round(raw, 4), "final": round(confidence, 4),
                       "factors": {"strength_of_evidence": round(base, 4), "conflict_penalty": round(conflict_pen, 4),
                                   "missing_info_penalty": round(missing_pen, 4), "source_trust": round(mean_trust, 4),
                                   "unverified_share": round(unverified_share, 4)}},
        "predicted_outcome": {"APPROVE": "VALID", "DENY": "INVALID"}.get(final),
        "documents": [{"name": d["name"], "kind": d["kind"]} for d in docs],
    }
    trace["graph"] = build_graph(trace)
    return trace


def build_graph(t: dict) -> dict:
    d = {"APPROVE": 1, "DENY": -1}.get(t["model_decision"], 0)
    nodes = [{"id": "decision", "type": "decision", "label": f'{t["decision"]} ({t["confidence"]["final"]:.0%})'}]
    edges = []
    for e in t["evidence"]:
        nodes.append({"id": e["id"], "type": "evidence", "role": e["role"], "label": f'{e["topic"]} = {e["value"]}',
                      "doc": e["doc"], "speaker": e.get("speaker", ""), "trust": e["source_trust"],
                      "quote": e["quote"], "verified": e["verified"]})
        if e["role"] in ("winner", "corroborating") and e["supports"] != "NEUTRAL":
            s = 1 if e["supports"] == "APPROVE" else -1
            edges.append({"source": e["id"], "target": "decision", "rel": "SUPPORTS" if s * d >= 0 else "OPPOSES",
                          "weight": abs(e.get("contribution", 0))})
    for c in t["conflicts"]:
        for a in c["alternatives"]:
            edges.append({"source": a["evidence_id"], "target": c["winner"]["evidence_id"], "rel": "CONTRADICTS", "weight": None})
    for i, p in enumerate(t["policies"]):
        if p["triggered"]:
            nodes.append({"id": f"pol{i}", "type": "policy", "label": f'{p["clause"]}: {p["effect"]}', "quote": p["quote"]})
            edges.append({"source": f"pol{i}", "target": "decision", "rel": "CONSTRAINS", "weight": None})
    for i, m in enumerate(t["missing"]):
        nodes.append({"id": f"miss{i}", "type": "gap", "label": f'missing: {m["info"]}', "could_flip": m["could_change_decision"]})
        edges.append({"source": f"miss{i}", "target": "decision", "rel": "UNCERTAINTY", "weight": None})
    return {"nodes": nodes, "edges": edges}


def explain(t: dict) -> str:
    if t["decision"] == "ESCALATE":
        head = (f'Claim {t["claim_id"]}: MANUAL REVIEW  (basis: {t["decision_basis"]}; '
                f'evidence alone leans {t["model_decision"]} at {t["confidence"]["final"]:.0%} confidence)')
    else:
        head = f'Claim {t["claim_id"]}: {t["decision"]}  (confidence {t["confidence"]["final"]:.0%}, basis: {t["decision_basis"]})'
    L = [head, "", "Evidence:"]
    for e in t["evidence"]:
        tag = e["role"].upper()
        who = f', {e["speaker"]}' if e.get("speaker") else ""
        L.append(f'  [{tag}] {e["topic"]} = {e["value"]}  <{e["doc"]}{who}, trust {e["source_trust"]:.2f}>  supports {e["supports"]}')
        L.append(f'        "{e["quote"]}"' + ("" if e["verified"] else "   <-- QUOTE NOT FOUND IN DOCUMENT"))
    for c in t["conflicts"]:
        flag = "  ** UNRESOLVED **" if c.get("unresolved") else ""
        L.append(f'\nCONFLICT on {c["topic"]}{flag}: {c["winner"]["doc"]} ({c["winner"]["value"]}) vs ' +
                 ", ".join(f'{a["doc"]} ({a["value"]})' for a in c["alternatives"]))
    for p in t["policies"]:
        if p["triggered"]:
            L.append(f'\nPOLICY {p["clause"]} -> {p["effect"]}: {p["rule"]}  (why: {p["why"]})')
    for m in t["missing"]:
        L.append(f'\nMISSING: {m["info"]}' + ("  [could change the decision]" if m["could_change_decision"] else ""))
    f = t["confidence"]["factors"]
    L.append(f'\nScore {t["score"]:+.2f} | evidence strength {f["strength_of_evidence"]:.2f}, conflict penalty {f["conflict_penalty"]:.2f}, '
             f'missing-info penalty {f["missing_info_penalty"]:.2f}, source trust {f["source_trust"]:.2f}')
    return "\n".join(L)