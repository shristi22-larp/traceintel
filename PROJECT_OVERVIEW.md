# TRACEINTEL — Complete Project Overview

### AI-Powered Digital Forensics Intelligence Platform
> **Tagline:** *Turning Digital Evidence into Actionable Intelligence.*

A college PBL project that analyses mobile forensic extraction reports (UFDR-style
data), finds the important evidence, flags suspicious patterns, rebuilds a timeline
of activity, maps relationships between people, and lets an investigator **ask
questions in plain English** — with every answer backed by the actual records.

---

## Table of contents
1. [What is TRACEINTEL?](#1-what-is-traceintel)
2. [The problem it solves](#2-the-problem-it-solves)
3. [What it can do — features with examples](#3-what-it-can-do--features-with-examples)
4. [How it works (end-to-end workflow)](#4-how-it-works-end-to-end-workflow)
5. [The AI assistant explained (with examples)](#5-the-ai-assistant-explained-with-examples)
6. [Suspicious-activity rules (with examples)](#6-suspicious-activity-rules-with-examples)
7. [The sample dataset](#7-the-sample-dataset)
8. [Technical architecture](#8-technical-architecture)
9. [Database design](#9-database-design)
10. [Forensic integrity & ethics](#10-forensic-integrity--ethics)
11. [Team structure](#11-team-structure)
12. [How to run it](#12-how-to-run-it)
13. [Status, limitations & roadmap](#13-status-limitations--roadmap)

---

## 1. What is TRACEINTEL?

When police seize a suspect's phone, a forensic tool extracts a **UFDR** (Universal
Forensic Extraction Device Report) — a dump of contacts, messages, calls, locations,
browser history, media and device events. A single report can hold **thousands of
records**. Reading them by hand is slow and error-prone.

**TRACEINTEL is a web application that does the heavy lifting.** An investigator
uploads the extracted data, and the system:
- verifies the evidence hasn't been tampered with (SHA-256),
- organises everything into a clean, searchable database,
- computes statistics and dashboards automatically,
- flags suspicious patterns as investigative *leads*,
- rebuilds a chronological **timeline** of what happened,
- draws an interactive **relationship graph** of who contacted whom,
- answers natural-language questions with an **evidence-grounded AI assistant**,
- and generates a professional **PDF investigation report**.

It behaves like a **digital forensic investigation assistant**.

---

## 2. The problem it solves

| Without TRACEINTEL | With TRACEINTEL |
|---|---|
| Manually scroll thousands of messages/calls | Instant search, filters, and stats |
| Easy to miss odd-hour or unknown-number activity | Automatic rule-based flagging |
| No single view of the sequence of events | Unified chronological timeline |
| Hard to see who's connected to whom | Interactive entity graph |
| Hours spent answering "who did X talk to?" | Ask in English, get a cited answer |
| Manual report writing | One-click PDF with integrity record |

---

## 3. What it can do — features with examples

TRACEINTEL has **10 interconnected modules**, all scoped to a single investigation
case. Examples below use the bundled synthetic case **`TI-2026-001 — Operation
Nightfall`** (568 records).

### 3.1 Overview Dashboard
Live statistics computed from the actual database — never hardcoded.
> **Example:** *568 evidence records · 60 contacts · 320 messages · 120 calls · 8
> suspicious findings · 3 unknown numbers.* An "activity by hour" chart shades the
> 22:00–04:00 window and shows real spikes there.

### 3.2 Investigations (Case Management)
Create and switch between cases. Each case isolates its own evidence, entities and
findings.
> **Example:** Create case `TI-2026-001`, "Operation Nightfall", investigator
> "Officer A. Rao", date 2026-11-20.

### 3.3 Evidence Upload & Processing
Upload a `.json` / `.csv` / `.tsv` export or load the folder-style sample. The
system validates the file, computes its **SHA-256 hash**, preserves the original
unaltered, then parses and normalises the records.
> **Example:** The sample ingests as SHA-256
> `e84c12c7844299ce7862…1cb78`, 568 records, status **parsed**, categories detected:
> contacts (60), messages (320), calls (120), locations (30), media (31),
> wifi (2), incidents (5).

### 3.4 Evidence Explorer
Browse every record with search, category filter, risk filter, date-range slider,
and a raw-source inspector.
> **Example:** Filter *Messages* + search `cash` → returns the message
> *"bring cash, no bank transfer"* from an unknown number; click to see its original
> JSON.

### 3.5 AI Investigation Assistant ⭐
Ask questions in plain English; the system retrieves the relevant records and
answers **from them**, citing each as `[R<id>]`. (See [section 5](#5-the-ai-assistant-explained-with-examples).)
> **Example:** *"What happened between 10 PM and 4 AM?"* → 132 night-window records
> retrieved, each cited.

### 3.6 Timeline Reconstruction
Merges all 477 time-stamped records (messages, calls, locations, browser, wifi,
incidents) into one chronological view with filters and CSV export.
> **Example:** You can watch *"meet at the back entrance; keep low"* (22:14) followed
> by *"20 grams of weed, need buyer"* — the sequence tells a story.

### 3.7 Suspicious Activity Detection ⭐
A transparent rule engine produces findings, each with risk level, reason, method,
and the exact supporting records. (See [section 6](#6-suspicious-activity-rules-with-examples).)
> **Example:** *HIGH — Frequent contact with unknown number +919700000000 (43
> interactions).*

### 3.8 Entity Relationship Graph
An interactive network: the device owner is the hub, known contacts are blue, and
high-traffic unknown numbers are red. Node size = interaction volume. Click any
entity to inspect its connections and evidence.
> **Example:** The owner node connects to 61 entities; +919700000000 shows up as a
> large red node with 43 interactions.

### 3.9 Investigation Report (PDF)
One click builds a professional PDF: case details, SHA-256 integrity, statistics,
frequent contacts, timeline highlights, all findings, entity analysis, an optional
AI summary, and methodology — with **facts kept separate from AI interpretation**.
> **Example:** `TRACEINTEL_TI-2026-001_<date>.pdf`, branded, page-numbered, with the
> "investigative leads, not proof" disclaimer on every page.

### 3.10 Settings
Shows AI configuration status, model, upload limits, database location and the
integrity model. API keys are read only from a local `.env` file.

---

## 4. How it works (end-to-end workflow)

```
Investigator
   │ 1. Create / select a case
   ▼
Evidence Upload  ──►  Validate ──► SHA-256 hash ──► Preserve original
   │                                                   │
   │                               2. Parse (JSON/CSV/folder)
   │                                                   ▼
   │                               Normalise into a common schema
   │                               (entities de-duplicated, records typed)
   ▼
Case-scoped Evidence Database (SQLite)
   │
   ├─► 3. Dashboard        (live statistics)
   ├─► 4. Explorer         (search / filter / inspect)
   ├─► 5. AI Assistant     (ask → retrieve → cited answer)
   ├─► 6. Timeline         (chronological merge)
   ├─► 7. Anomaly engine   (rule-based findings)
   ├─► 8. Entity graph     (relationship network)
   └─► 9. PDF report       (consolidated, court-presentable)
```

---

## 5. The AI assistant explained (with examples)

**The key idea: grounded retrieval, not a blind database dump.** The assistant
never sends the whole database to the AI. Instead:

1. **Parse** the question into structured filters — entities, time window, record
   types, keywords, "unknown numbers".
2. **Retrieve** only the matching records from the active case.
3. **Synthesise** an answer with Google Gemini, constrained to those records, citing
   each as `[R<id>]`.
4. **Validate** the citations — any id the model invents is dropped.

**Guardrails:** it never fabricates messages/times/locations; it separates fact from
interpretation; it makes **no legal conclusions**; and if nothing matches it says so.

### Worked examples (on the sample case)

| Question | What it retrieves | Example grounded result |
|---|---|---|
| *"What happened between 10 PM and 4 AM?"* | 132 night-window records | lists calls/messages like `[R181] 22:14 Contact 42 → owner: "meet at the back entrance; keep low"` |
| *"Show all messages exchanged with unknown numbers."* | 79 messages with non-contacts | `[R68] +919700000000 → owner: "bring cash, no bank transfer"` |
| *"Find messages that mention cash or money."* | 13 messages | the cash/no-bank-transfer thread |
| *"Show the location history on 2025-10-06."* | 30 GPS points | each with coordinates and time |
| *"Find messages about unicorns on mars."* | 0 records | **"No matching evidence found."** (no hallucination) |

> **Without an API key**, retrieval and the cited evidence panel still work — the key
> only adds the natural-language write-up on top.

---

## 6. Suspicious-activity rules (with examples)

All rules are transparent and tunable. Each finding has a **risk level, reason,
detection method, confidence,** and **supporting evidence IDs**.

| Rule | What it flags | Example finding on the sample |
|---|---|---|
| **Odd-hours** | Calls/messages in 22:00–04:00 | *HIGH — 108 calls/messages during 22:00–04:00* |
| **Unknown-contact frequency** | Heavy traffic with numbers not in contacts | *HIGH — +919700000000, 43 interactions* |
| **Communication spikes** | A day far above the average (>2σ) | (not triggered on this dataset) |
| **Source incidents** | Pre-labelled incidents in the extraction | *HIGH — "20 grams of weed, need buyer"* |
| **Implausible location jump** | Impossible travel speed between GPS fixes | (not triggered on this dataset) |

On the sample, the engine produces **8 findings** (1 odd-hours, 2 unknown-number,
5 incidents). Rules that don't trigger are honestly reported as such — nothing is
forced.

> **Important:** findings are **investigative leads, not proof of criminal conduct.**

---

## 7. The sample dataset

A **synthetic, fictional** dataset (`data/sample/fake_ufdr/`) — safe to use with no
real evidence. It represents a Samsung Galaxy S21 extraction for "John Doe":

| Category | Count | Notes |
|---|---|---|
| Contacts | 60 | names, phones |
| Messages | 320 | SMS / Telegram / WhatsApp, some to unknown numbers |
| Calls | 120 | incoming/outgoing/missed, durations |
| Locations (GPS) | 30 | Bangalore-area coordinates on 2025-10-06 |
| WiFi logs | 2 | SSID/BSSID |
| Incidents | 5 | pre-labelled suspicious events |
| Media (images) | 30 | plus 1 video stub |

It deliberately mixes **benign** activity (dinner plans, birthdays) with
**suspicious** signals (two high-traffic unknown numbers, odd-hour messages, "cash /
no bank transfer", "do not bring your phone", "fake IDs ready") so every feature has
something real to find.

---

## 8. Technical architecture

**Stack:** Python · Streamlit · SQLModel · SQLite · Google Gemini · Pandas · Plotly ·
NetworkX · PyVis · ReportLab.

```
app.py                         Streamlit entry: dark theme, sidebar nav, routing
traceintel/
  config.py   db.py   models.py   integrity.py   audit.py
  parsers/    ufdr_folder.py  json_parser.py  csv_parser.py  normalizer.py
  services/   case · evidence · stats · retrieval · ai · timeline ·
              anomaly · graph · report   (UI-agnostic business logic)
  ui/         theme · state · pages/
data/
  sample/fake_ufdr/            synthetic dataset (preserved)
  cases/case_<id>/originals/   preserved original evidence per case
  traceintel.db                SQLite database (all cases, scoped by case_id)
```

**Why it's layered this way:** the service layer imports no Streamlit, so parsing,
retrieval, anomaly detection and reporting are all **unit-testable without the UI**,
and five team members can work in parallel without colliding.

---

## 9. Database design

A normalised, case-scoped schema. A single `EvidenceRecord` table with a
`record_type` discriminator makes the timeline, graph and anomaly engine trivial to
build over one query. Every record keeps its original `raw_json` so the source is
never lost.

```
Case ──1:N──► EvidenceFile ──1:N──► EvidenceRecord ◄──N:1── Entity
   │                                      │
   └──1:N──► AnomalyFinding               └── (source/target entity, timestamp,
             AuditLog                          content, lat/lon, risk, raw_json)
```

- **Case** — case number, name, investigator, dates, status.
- **EvidenceFile** — filename, type, **sha256_hash**, size, parse status.
- **Entity** — de-duplicated person/number; `is_known`, `is_owner`.
- **EvidenceRecord** — the unified record (message/call/location/…); keeps `raw_json`.
- **AnomalyFinding** — a lead with risk, reason, method, evidence IDs.
- **AuditLog** — chain-of-custody of important actions.

---

## 10. Forensic integrity & ethics

- **SHA-256** computed on every upload *before* parsing; originals preserved unaltered.
- **Audit trail** for case creation and ingestion.
- **Facts vs. interpretation:** AI output is labelled interpretation, kept separate
  from source records, and never stated as proof.
- **No legal conclusions:** the AI will not declare anyone guilty.
- **Secrets:** the Gemini key lives only in a git-ignored `.env`; it is never stored
  in the database, logged, or sent anywhere except the Gemini API.
- **Honest scope:** supported formats are stated plainly; we do not claim to parse
  every vendor's binary UFDR container.

---

## 11. Team structure (5 members)

| Member | Responsibility |
|---|---|
| **M1** | Frontend & UI/UX (theme, navigation, pages) |
| **M2** | Backend & database (schema, integrity, case management) |
| **M3** | UFDR parsing & evidence processing (parsers, normaliser) |
| **M4** | AI investigation assistant (retrieval, grounding, citations) |
| **M5** | Timeline, anomaly detection, graph & reporting |

Full breakdown, dependencies and testing responsibilities are in
[`TEAM_TASKS.md`](TEAM_TASKS.md).

---

## 12. How to run it

```powershell
cd traceintel
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# optional — enables AI written answers:
copy .env.example .env   # then add your Gemini key to GEMINI_API_KEY

streamlit run app.py
```

Open <http://localhost:8501> → **Investigations** (create a case) → **Evidence
Upload → Load sample dataset** → explore. A free Gemini key:
<https://aistudio.google.com/app/apikey>.

---

## 13. Status, limitations & roadmap

**Status: all 10 modules implemented and verified.** Only the AI's written answers
and the report's AI summary require a Gemini key; everything else runs offline.

**Known limitations (stated honestly):**
- Synthetic test data — not real-world complexity.
- Parses JSON / CSV / folder extractions, **not** vendor binary UFDR containers.
- Timestamps are treated as recorded (no time-zone normalisation).
- No authentication yet; XML input and an automated test suite are future work.

**Roadmap / possible extensions:**
- Investigator login & role-based access.
- XML parser to complete the "JSON / XML / CSV" format set.
- Semantic (vector) search for the AI assistant.
- Map-based location view; multi-case correlation.
- Automated `pytest` suite.

**Related documents:** [`README.md`](README.md) ·
[`TEAM_TASKS.md`](TEAM_TASKS.md) · [`DEMO.md`](DEMO.md) ·
[`PROJECT_AUDIT.md`](../PROJECT_AUDIT.md) ·
[screenshots](docs/screenshots/README.md).

---

*TRACEINTEL — a genuinely functional college PBL prototype: a working forensic
intelligence platform, not a UI mockup.*
