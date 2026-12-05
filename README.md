# TrustChain – Self-Auditing AI Decision Engine

**An explainable, evidence-driven decision system with tamper-evident audit trails and outcome-based calibration.**

## Overview

TrustChain is an AI-assisted decision engine designed to analyse claims using information extracted from multiple supporting documents. Instead of relying solely on an LLM-generated decision, it combines structured AI extraction with deterministic Python-based verification, evidence weighting, conflict detection, policy evaluation, and confidence assessment.

The system generates explainable decisions — **APPROVE, DENY, or ESCALATE** — while maintaining a hash-linked audit history of important operations.

## Key Features

### 1. Document Ingestion
- Accepts uploaded PDF documents and pasted document text.
- Extracts text and stores document information and metadata.
- Provides a REST API for claim submission.

### 2. AI-Powered Evidence Extraction
- Uses Groq LLM through LangChain for structured information extraction.
- Identifies facts, topics, values, source documents, and supporting quotations.
- Classifies evidence as supporting, opposing, or neutral.
- Captures evidence strength, speaker, and scope.

### 3. Evidence Verification
- Checks extracted quotations against their referenced source documents.
- Uses normalized text matching to verify quotation presence.
- Assigns zero evidence weight to unverified quotations.

### 4. Conflict Detection
- Aligns semantically similar topics across documents.
- Compares facts based on topic, value type, and scope.
- Uses source reliability and evidence strength when evaluating conflicting information.
- Identifies dissenting evidence and supports escalation when material disagreements remain unresolved.

### 5. Explainable Decision Engine
- Aggregates supporting and opposing evidence using weighted scoring.
- Evaluates policy rules and evidence inconsistencies.
- Considers missing information and unresolved conflicts.
- Produces APPROVE, DENY, or ESCALATE outcomes.
- Generates confidence assessments and structured decision traces.

### 6. Self-Auditing Mechanism
- Maintains a sequential audit event history.
- Uses SHA-256 hashing to link events.
- Includes event type, payload, timestamp, and previous event hash in hash generation.
- Recomputes hashes and verifies previous-hash relationships to identify inconsistencies.

### 7. Outcome Feedback & Calibration
- Allows users to record VALID or INVALID feedback with notes.
- Compares recorded outcomes with predicted decisions.
- Updates source-trust estimates and confidence calibration.
- Uses updated estimates in subsequent claim analyses.

## System Architecture

The application follows a modular backend architecture:

```text
                 Claim Submission
                        |
                        v
                 Django REST API
                        |
                        v
                Document Processing
                        |
                        v
              AI Evidence Extraction
                 (Groq + LangChain)
                        |
                        v
               Evidence Verification
                        |
                        v
                Conflict Detection
                        |
                        v
                Decision Engine
                        |
             +----------+----------+
             |          |          |
             v          v          v
          APPROVE      DENY     ESCALATE
             |          |          |
             +----------+----------+
                        |
                        v
              Decision Trace & Graph
                        |
                        v
                 Audit Trail
                        |
                        v
               Outcome Feedback
                        |
                        v
           Trust & Confidence Calibration
```

## Technology Stack

| Component | Technology |
|---|---|
| Backend | Python, Django |
| API Layer | Django REST Framework |
| AI Integration | Groq LLM, LangChain |
| Evidence Processing | Python |
| Database | SQLite |
| Audit Integrity | SHA-256 |
| Testing | Django Test Framework |

## Decision Logic

The decision engine evaluates verified evidence using source-trust estimates and evidence strength.

- Supporting evidence contributes positively.
- Opposing evidence contributes negatively.
- Neutral evidence does not contribute to the decision score.
- Unverified evidence receives zero weight.

The initial score interpretation uses the following thresholds:

| Normalized Score | Initial Outcome |
|---|---|
| Score ≥ +0.20 | APPROVE |
| Score ≤ −0.20 | DENY |
| Between thresholds | ESCALATE |

These thresholds provide an initial classification. Policy violations, material conflicts, missing information, and low confidence may influence the final outcome and trigger escalation.

## Audit Trail

TrustChain uses a hash-linked event sequence to make changes to the recorded audit history detectable.

Each event hash incorporates:

- Event type
- Event payload
- Timestamp
- Previous event hash

The verification process recalculates event hashes and checks the links between consecutive events.

**Note:** This is a tamper-evident audit mechanism, not an immutable blockchain implementation. Audit records are stored in the application's SQLite database.

## API Overview

The backend exposes REST endpoints for claim management and analysis.

| Operation | Method | Endpoint |
|---|---|---|
| Submit a claim | POST | `/api/claims/` |

The claim submission endpoint accepts uploaded documents or pasted document text.

Additional backend functionality supports claim analysis, audit verification, and outcome feedback. Refer to the project's URL configuration for the exact endpoint paths.

## Running Locally

### Prerequisites

- Python 3.x
- pip
- Groq API credentials

### Installation

Clone the repository:

```bash
git clone <repository-url>
cd <project-directory>
```

Create and activate a virtual environment:

```bash
python -m venv venv
```

Windows:

```bash
venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Configure the Groq API credentials using the environment variable expected by the project settings.

Run database migrations:

```bash
python manage.py migrate
```

Start the development server:

```bash
python manage.py runserver
```

The backend will be available at:

```text
http://127.0.0.1:8000/
```


