"""The AI part: LangChain + Groq reads documents and returns structured facts with quotes.
The AI never decides anything and never sets confidence. It only extracts."""
from __future__ import annotations

import os
from typing import Literal

from langchain_core.prompts import ChatPromptTemplate
from langchain_groq import ChatGroq
from pydantic import BaseModel, Field


class Fact(BaseModel):
    topic: str = Field(description="short snake_case name of what this fact is about, e.g. damage_amount, accident_date. "
                                   "Use the SAME topic name when different documents talk about the same thing.")
    value: str = Field(description="the value stated in the document")
    doc: str = Field(description="exact document name this came from")
    quote: str = Field(description="exact sentence copied word for word from that document")
    supports: Literal["APPROVE", "DENY", "NEUTRAL"] = Field(description="does this fact favour paying the claim?")
    strength: int = Field(description="1 (weak) to 5 (very strong) importance for the decision")
    speaker: str = Field(default="", description="NAME ONLY (no role) of the person whose account this is, e.g. 'Aarav Mehta'. "
                                                 "Empty if it is the document's own record/observation. Statements by different "
                                                 "people are ALWAYS separate facts, even inside one document.")
    scope: Literal["total", "line_item", "n/a"] = Field(default="n/a", description="for money amounts: 'total' for a grand total/sum, "
                                                        "'line_item' for ONE component (a part, labour line); otherwise 'n/a'")


class Missing(BaseModel):
    info: str = Field(description="the information that is absent")
    why_it_matters: str = Field(default="", description="short reason it matters")
    could_change_decision: bool = Field(default=False, description="true if having it could change the decision")


class PolicyRule(BaseModel):
    clause: str = Field(description="clause number or short name from the policy document")
    rule: str = Field(description="the rule in plain words")
    effect: Literal["DENY", "ESCALATE"] = Field(description="what happens if THIS CLAIM BREAKS the rule")
    doc: str
    quote: str = Field(description="exact sentence copied word for word from the policy document")
    why: str = Field(description="first check the claim facts against the rule, step by step, then state whether it is broken")
    violated: bool = Field(description="true ONLY if this claim BREAKS the rule, so the effect must apply. "
                                       "If the claim complies with the rule, or it cannot be determined, false.")


class SourceInfo(BaseModel):
    doc: str
    kind: str = Field(description="short snake_case type, e.g. policy, police_report, repair_estimate, claimant_statement")
    authority: int = Field(description="1-5: how objective and official this kind of document is")


class Extraction(BaseModel):
    sources: list[SourceInfo]
    facts: list[Fact]
    policy_rules: list[PolicyRule]
    missing: list[Missing]


SYSTEM = """You are an evidence extractor for insurance claim review. You do NOT make the decision.

Rules:
- Use ONLY what is written in the documents. Never invent facts.
- Every fact and every policy rule needs a quote copied EXACTLY, word for word, from the named document.
- Use consistent snake_case topic names across documents, so disagreements between documents can be detected.
- If two documents give different values for the same thing (e.g. the cost of the damage, the date of the accident), extract BOTH as separate facts.
- BE SELECTIVE. Extract only facts that bear on whether the claim should be paid: how and when the incident happened, who was at fault, each party's own account of the event, amounts claimed vs assessed, licence or authorisation, police involvement, reporting delay, damage observed, and anything inconsistent. SKIP identifiers and boilerplate (claim ID, policy number, names, addresses, registration numbers, station names, form headings).
- Keep every quote to the shortest single sentence or phrase that proves the fact (under 150 characters).
- Use the same topic name for the same question across documents, e.g. 'how_collision_happened' for each party's account of the collision.
- facts are ONLY facts about THIS claim and incident. Do NOT turn the policy's rules into facts; put them in policy_rules instead.
- supports: APPROVE or DENY only if the fact directly affects whether the claim is valid. Background details are NEUTRAL.
- policy_rules.violated: true ONLY if the documents clearly show this claim BREAKS the rule. A claim that complies with a rule is NOT a violation (violated=false). If you cannot tell, set false and add the unknown to missing.
- policy_rules: list the rules in the policy that could matter for this claim and say whether the claim breaks each one.
- missing: list information that is absent but would matter (e.g. no medical report, no photos).
- sources: for every document give its kind and how authoritative it is (official reports 4-5, estimates 3-4, the claimant's own statement 1-2).
- SPEAKERS: when a document records what different people said (e.g. a police report with each driver's account), extract each person's account as its OWN fact with speaker set to that person's name. Never merge or average accounts. A claim form or claimant statement is the claimant's own account: set speaker to the claimant's name, spelled the same way everywhere.
- AMOUNTS: scope='total' for grand totals, 'line_item' for individual components. A total and a line item are DIFFERENT quantities: give them different topics (e.g. repair_estimate_total vs repair_line_item_bumper).
- DATES AND TIMES: put the date and the time in separate facts with separate topics (incident_date, incident_time).
- Policy coverage is not approval: a fact that only says the policy covers this kind of loss/vehicle is NEUTRAL. Use APPROVE only for claim-specific facts proven by the documents.
- Something absent (no photos, no witness, no report) is never a fact and never supports DENY. Put it under missing."""


PREFERRED_MODELS = [
    "openai/gpt-oss-120b",
    "llama-3.3-70b-versatile",
    "openai/gpt-oss-20b",
    "qwen/qwen3.8-27b",
    "llama-3.1-8b-instant",
]


def pick_model(available: list[str]) -> str:
    """Use GROQ_MODEL from .env if set, otherwise the best model this API key can actually use."""
    forced = os.getenv("GROQ_MODEL")
    if forced:
        return forced
    for m in PREFERRED_MODELS:
        if m in available:
            return m
    raise RuntimeError("None of the preferred models are on your key. Available: " + ", ".join(sorted(available)) +
                       ". Set GROQ_MODEL=<one of them> in backend/.env")


def get_llm():
    key = os.getenv("GROQ_API_KEY")
    if not key:
        raise RuntimeError("GROQ_API_KEY is missing. Put it in backend/.env")
    from groq import Groq
    available = [m.id for m in Groq(api_key=key).models.list().data]
    model = pick_model(available)
    print(f"[extract] using Groq model: {model}")
    opts = dict(model=model, temperature=0, api_key=key, max_tokens=8000, max_retries=4)
    if model.startswith("openai/gpt-oss"):
        try:   # reasoning models spend output tokens on thinking; keep that small so the answer is not cut off
            return ChatGroq(**opts, reasoning_effort="low")
        except Exception:  # noqa: BLE001  (older langchain-groq without the option)
            pass
    return ChatGroq(**opts)


class TopicGroup(BaseModel):
    canonical: str = Field(description="one snake_case name for the shared topic")
    members: list[str] = Field(description="the topic names that mean the same thing")


class TopicGroups(BaseModel):
    groups: list[TopicGroup]


def apply_topic_map(facts: list[dict], groups: list[dict]) -> list[dict]:
    mapping = {t: g["canonical"] for g in groups for t in g["members"]}
    for f in facts:
        f["topic"] = mapping.get(f["topic"], f["topic"])
    return facts


MERGE_SYSTEM = """Below are fact topics extracted from different documents about one insurance claim.
Group topics that describe the SAME real-world thing, even if named differently, so that disagreements between
documents can be detected. Example: 'claimed_damage_amount' and 'repair_estimate_total' both describe the cost of
the damage, so they belong in one group. A claimant's own figure and an independent figure for the same quantity
BELONG TOGETHER: that disagreement is exactly what we want to detect. Different accounts of the same event also belong together, e.g. one document says the vehicle was stationary and
another says it moved backwards: that contradiction is exactly what we want to detect. Leave topics that are clearly unrelated out.
Never group a total with a line item, or a date with a time. Keep different people's accounts as separate entries (they may share a topic, but do not merge them)."""


def merge_topics(llm, facts: list[dict]) -> list[dict]:
    """Second small AI pass: make different documents use the same topic name for the same thing."""
    lines = "\n".join(sorted({
        f"{f['topic']} = {f['value']}  (from {f['doc']}, speaker: {f.get('speaker') or '-'}, scope: {f.get('scope', 'n/a')})"
        for f in facts}))
    prompt = ChatPromptTemplate.from_messages([("system", MERGE_SYSTEM), ("human", "{lines}")])
    try:
        groups = (prompt | llm.with_structured_output(TopicGroups)).invoke({"lines": lines}).model_dump()["groups"]
        print(f"[extract] topic groups: {[(g['canonical'], g['members']) for g in groups]}")
        return apply_topic_map(facts, groups)
    except Exception as e:  # noqa: BLE001  - merging is a bonus; never block the main flow
        print(f"[extract] topic merge failed: {e}")
        return facts


class SamePair(BaseModel):
    reasoning: str = Field(description="one sentence: what does each fact measure?")
    same_quantity: bool = Field(description="true if both facts state the SAME real-world quantity (for example both are "
                                            "the cost of the damage), so that different numbers would mean the documents disagree")


PAIR_SYSTEM = """Two facts come from two different documents about one insurance claim.
Decide whether they describe the SAME real-world quantity. Example: a claimant's 'estimated damage 14,000' and a garage's
'total repair cost 6,200' are the same quantity (the cost of the damage), even though the numbers differ.
Different quantities (a claim amount vs a policy limit, a number of days vs a cost, a grand total vs one line item) are NOT the same."""


def ask_same(llm, a: dict, b: dict) -> bool:
    prompt = ChatPromptTemplate.from_messages([("system", PAIR_SYSTEM), ("human",
        "Fact A: {ta} = {va}  (quote: \"{qa}\")\nFact B: {tb} = {vb}  (quote: \"{qb}\")")])
    r = (prompt | llm.with_structured_output(SamePair)).invoke(
        {"ta": a["topic"], "va": a["value"], "qa": a["quote"], "tb": b["topic"], "vb": b["value"], "qb": b["quote"]})
    return r.same_quantity


def merge_numeric_pairs(llm, facts: list[dict], skip_docs: set, max_pairs: int = 8) -> list[dict]:
    """Reliable second pass: for numeric facts from different documents with different topic names, ask a narrow
    yes/no question. If yes, give them the same topic so the engine can see the disagreement."""
    from .engine import parse_num
    pairs = [(a, b) for i, a in enumerate(facts) for b in facts[i + 1:]
             if a["doc"] != b["doc"] and a["topic"] != b["topic"]
             and a.get("scope") == b.get("scope")
             and a["doc"] not in skip_docs and b["doc"] not in skip_docs
             and parse_num(a["value"]) is not None and parse_num(b["value"]) is not None][:max_pairs]
    for a, b in pairs:
        if a["topic"] == b["topic"]:   # already merged through an earlier pair
            continue
        try:
            same = ask_same(llm, a, b)
        except Exception as e:  # noqa: BLE001
            print(f"[extract] pair check failed: {e}")
            continue
        print(f"[extract] same quantity? {a['topic']} vs {b['topic']} -> {same}")
        if same:
            b["topic"] = a["topic"]
    return facts


def extract(docs: list[dict], max_chars: int = 12000) -> dict:
    """docs: [{name, text}] -> Extraction as a plain dict"""
    body = "\n\n".join(f"=== DOCUMENT: {d['name']} ===\n{d['text'][:max_chars]}" for d in docs)
    prompt = ChatPromptTemplate.from_messages([("system", SYSTEM), ("human", "{docs}\n\n{limit}")])
    llm = get_llm()
    chain = prompt | llm.with_structured_output(Extraction)
    last = None
    limits = [  # each retry asks for a shorter answer, because long answers are what gets cut off
        "Extract at most 18 facts. Be selective and keep quotes short.",
        "Your previous answer was too long and got cut off. Extract at most 12 facts, quotes under 100 characters.",
        "Your previous answers were too long. Extract at most 8 facts, quotes under 80 characters, keep every field short.",
    ]
    for attempt in range(3):
        try:
            print(f"[extract] attempt {attempt + 1}: {limits[attempt]}")
            result = chain.invoke({"docs": body, "limit": limits[attempt]}).model_dump()
            result["facts"] = merge_topics(llm, result["facts"])
            policy_docs = {x["doc"] for x in result["sources"] if x["kind"] == "policy"}
            result["facts"] = merge_numeric_pairs(llm, result["facts"], policy_docs)
            return result
        except Exception as e:  # noqa: BLE001
            last = e
            print(f"[extract] attempt {attempt + 1} failed: {str(e)[:200]}")
    raise RuntimeError(f"Extraction failed: {last}")