# TRACEINTEL — AI-Powered Digital Forensics Intelligence Platform

> **Turning Digital Evidence into Actionable Intelligence.**

TRACEINTEL ingests forensic extraction reports (UFDR-style JSON / CSV, or a
folder-style extraction), verifies and preserves them with a SHA-256 hash,
normalizes the records into a case-scoped evidence database, and turns them into
navigable intelligence: a statistics dashboard, evidence explorer, a unified
timeline, suspicious-activity leads, an entity graph, and an **evidence-grounded
AI assistant** — with a court-presentable PDF report.

**Guiding principle:** facts (records in the database) are always kept separate
from interpretation (AI / heuristic output), and the system never asserts guilt.

---

## Status

| Module | State |
|---|---|
| Case management | ✅ Working |
| Evidence upload + SHA-256 + original preservation | ✅ Working |
| Parsing & normalization (JSON / CSV / folder UFDR) | ✅ Working |
| Overview dashboard (real stats) | ✅ Working |
| Evidence explorer (search / filter / sort / inspect) | ✅ Working |
| AI Investigation Assistant (grounded RAG, cited evidence) | ✅ Working¹ |
| Timeline reconstruction | ✅ Working |
| Suspicious activity detection (rule engine) | ✅ Working |
| Entity relationship graph (NetworkX + PyVis) | ✅ Working |
| PDF investigation report (ReportLab) | ✅ Working |

¹ Retrieval, citations and the "no evidence" path work without a key; the
natural-language *answer* needs `GEMINI_API_KEY` in `.env`.

**All 10 modules are implemented.** Only the AI's natural-language synthesis and
the report's AI summary depend on a Gemini key; every other feature runs offline.

### New in v0.2 — interface and analysis upgrade

- **Dark and light modes** — toggle in the sidebar; native widgets, charts and
  every 3D view switch together.
- **3D page background** — frosted "evidence slides" float over a perspective
  grid floor behind every page, shifting with the pointer and as you scroll.
  Sidebar, header, charts, tables and panels are frosted glass over it. Runs at
  ~30 fps, pauses in background tabs, and stays still with reduced motion.
- **3D case viewport** (Overview) — the device as a holographic globe, its
  most-contacted entities on orbits, unsaved heavy-traffic numbers marked as red
  targets, and an "intercepted transmission" line decoding real flagged messages.
  Follows the pointer for parallax.
- **3D entity network** — WebGL force graph; particles flow along each link in
  proportion to its traffic; click a node to fly to it. 2D view kept as a fallback.
- **Geo intelligence** — tilted 3D map of the movement trail; column height is
  time; impossible-speed legs shown in red.
- **Pattern of life** — weekday × hour heatmap on the Overview.
- **Integrity check** — re-hashes every preserved original and reports verified,
  changed or missing (Evidence upload).
- **Chain of custody** — a page listing every recorded action, exportable to CSV.
- **Typography** — Archivo Expanded (headlines), IBM Plex Sans (interface),
  IBM Plex Mono (numbers, hashes, evidence IDs).
- **Hardening** — evidence text is HTML-escaped wherever it's rendered; 3D views
  respect reduced-motion and degrade gracefully offline.

The 3D views load three.js (0.184.0) and 3d-force-graph (1.79.1) from jsDelivr, and
the map uses CARTO basemap tiles, so they need an internet connection.

📸 **Screenshots:** see [docs/screenshots/](docs/screenshots/README.md).
🎬 **Demo script:** see [DEMO.md](DEMO.md).

Placeholder pages in the app state clearly that they are planned — nothing is faked.

---

## Quick start (Windows / PowerShell)

```powershell
cd traceintel
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# (optional) enable the AI assistant later:
copy .env.example .env   # then put your Gemini key in GEMINI_API_KEY

streamlit run app.py
```

Then open <http://localhost:8501>, go to **Investigations** → create a case (or use
the pre-seeded sample case), open **Evidence Upload** → **Load sample dataset**,
and explore.

### Running the tests

```powershell
cd traceintel
pytest
```

The suite (`tests/`) covers integrity hashing, the JSON/CSV/XML parsers,
normalization and entity resolution, grounded retrieval, the anomaly rules, and
dashboard statistics. It runs against an isolated temporary database, so it never
touches `data/traceintel.db`.

### Supported evidence formats

- Folder-style UFDR extraction (the bundled `data/sample/fake_ufdr` layout) — via **Load sample dataset**.
- `.json` exports — category-keyed objects or typed/flat record lists.
- `.csv` / `.tsv` exports — category inferred from the header row.
- `.xml` exports — category containers (`<messages><message>…`) or flat typed
  records; DTD/entity declarations are rejected for safety.

Vendor-specific binary UFDR containers are **not** claimed as supported. Export
them to JSON/CSV first. We do not overstate compatibility we have not tested.

---

## Architecture

```
app.py                         Streamlit entry: theme, sidebar nav, routing
traceintel/
  config.py                    settings (.env), paths
  db.py                        SQLite engine + sessions
  models.py                    normalized, case-scoped schema (SQLModel)
  integrity.py                 SHA-256 + immutable original storage
  audit.py                     audit trail
  parsers/                     ufdr_folder · json · csv · normalizer
  services/                    case · evidence · stats  (UI-agnostic logic)
  ui/                          theme · state · pages/
data/
  sample/fake_ufdr/            synthetic dataset (preserved, never modified)
  cases/case_<id>/originals/   preserved original evidence per case
  traceintel.db                SQLite database (all cases, scoped by case_id)
```

The **service layer imports no Streamlit** — parsing, stats and (upcoming) AI
logic are unit-testable without the UI, so the five team members work in
parallel without colliding. See [TEAM_TASKS.md](TEAM_TASKS.md).

### Data model (normalized)

`Case → EvidenceFile → EvidenceRecord` (one table, `record_type` discriminator),
with de-duplicated `Entity` rows for people/numbers and an `AnomalyFinding`
table for leads. Every record keeps its original `raw_json`, so the source is
never lost and can always be inspected.

---

## Forensic integrity & safety

- **SHA-256** computed on every upload before any parsing.
- **Original evidence preserved** unaltered under `data/cases/…/originals/`.
- **Audit trail** for case creation and ingestion.
- API keys live only in `.env` (git-ignored) — never committed, never stored in
  the database, never logged.
- Findings are **investigative leads**, not proof of criminal conduct. AI output
  is interpretation, kept separate from source records, and makes no legal
  conclusions.

---

## Credits & license

TRACEINTEL is an independent project. It was inspired by, and reuses concepts
(sample dataset, Gemini client pattern, offline search) from the MIT-licensed
[`vishnunandan555/ufdr-analyzer-sih25`](https://github.com/vishnunandan555/ufdr-analyzer-sih25);
that project's MIT notice is retained for any adapted code. See
[PROJECT_AUDIT.md](../PROJECT_AUDIT.md) for the full reuse analysis. Synthetic
data only — never use real forensic evidence without proper authorization.
