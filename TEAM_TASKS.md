# TEAM_TASKS.md — Five-Member Task Division

TRACEINTEL is deliberately layered so five members work in parallel. The shared
contract is the **database schema** (`traceintel/models.py`) and the
**service interfaces** (`traceintel/services/`). Agree on those first; then each
member builds against stable interfaces.

Legend: ✅ built · 🔜 to build

---

## Member 1 — Frontend & UI/UX

**Owns:** `app.py`, `traceintel/ui/` (theme, state, pages).

| Task | Files | State |
|---|---|---|
| Dark forensic theme + components | `ui/theme.py` | ✅ |
| Sidebar nav + case selector | `app.py` | ✅ |
| Dashboard layout | `ui/pages/dashboard.py` | ✅ |
| Explorer UI | `ui/pages/explorer.py` | ✅ |
| Timeline / Anomaly / Graph / Report page UIs | `ui/pages/…` | 🔜 |

**Depends on:** stats/service outputs (M2/M5). **Testing:** visual QA, responsive layout, empty-state handling.

---

## Member 2 — Backend & Database

**Owns:** `config.py`, `db.py`, `models.py`, `integrity.py`, `audit.py`,
`services/case_service.py`.

| Task | Files | State |
|---|---|---|
| Normalized schema | `models.py` | ✅ |
| Engine / sessions | `db.py` | ✅ |
| SHA-256 + original preservation | `integrity.py` | ✅ |
| Case CRUD + audit | `case_service.py`, `audit.py` | ✅ |
| User/auth (optional, advanced) | — | 🔜 |

**Depends on:** nothing (foundation). **Testing:** schema migrations, case isolation, hashing correctness.

---

## Member 3 — UFDR Parsing & Evidence Processing

**Owns:** `parsers/` (ufdr_folder, json, csv, normalizer),
`services/evidence_service.py`, `data/sample/`.

| Task | Files | State |
|---|---|---|
| Folder / JSON / CSV parsers | `parsers/*.py` | ✅ |
| Entity resolution + normalization | `parsers/normalizer.py` | ✅ |
| Ingestion pipeline (validate→hash→preserve→parse) | `evidence_service.py` | ✅ |
| XML parser (+ safety against entity-expansion) | `parsers/xml_parser.py` | ✅ |
| Automated test suite (`pytest`) | `tests/` | ✅ |
| More synthetic scenarios | `data/` | 🔜 |

**Depends on:** schema (M2). **Testing:** malformed/missing data, category detection, record counts.

---

## Member 4 — AI Investigation Assistant

**Owns (to build):** `services/ai_service.py`, `ui/pages/ai.py`.

| Task | State |
|---|---|
| Gemini client (hardened, lazy, key from `.env`) | ✅ |
| Query understanding → structured retrieval filters | ✅ |
| Grounded retrieval from `EvidenceRecord` (no blind DB dump) | ✅ |
| Answer with **cited evidence IDs** + guardrails (no fabrication, no legal conclusions) | ✅ |
| Citation validation (cited IDs must exist) | ✅ |
| Persist chat history to DB (optional) | 🔜 |

**Depends on:** records + stats (M2/M3/M5). **Testing:** grounding accuracy, "no evidence found" path, API-failure handling.

---

## Member 5 — Timeline, Anomaly Detection, Graphs & Reports

**Owns (to build):** `services/timeline_service.py`, `anomaly_service.py`,
`graph_service.py`, `report_service.py` + their pages.

| Task | State |
|---|---|
| Unified chronological timeline (+filters/export) | ✅ |
| Rule-based anomaly engine → `AnomalyFinding` rows | ✅ |
| NetworkX/PyVis entity graph + inspector | ✅ |
| ReportLab PDF (facts vs. AI interpretation separated) | ✅ |

**Depends on:** records + entities (M2/M3), AI summary (M4). **Testing:** ordering, rule precision, graph correctness, PDF integrity section.

---

## Integration & dependency map

```
M2 (schema/db) ──▶ everyone
M3 (parsing) ─────▶ records ──▶ M5 analytics ──▶ M1 UI
                    records ──▶ M4 AI ──▶ M5 report
M1 (UI) consumes service outputs from M2/M3/M4/M5
```

**Integration rule:** no page reads the database directly — it calls a service
function. New analytics return plain dicts/lists so the UI stays decoupled.

**Branch strategy (suggested):** one feature branch per member
(`feat/ui`, `feat/backend`, `feat/parsing`, `feat/ai`, `feat/analytics`),
PR into `main`, with the schema changes landing first.
