# TRACEINTEL — Screenshots

Captured from the running app on the bundled synthetic case
`TI-2026-001 — Operation Nightfall` (568 records). Use these in your report,
slides, and README.

### 1. Overview Dashboard
Live statistics computed from real records — 568 evidence records, 8 suspicious
findings, 3 unknown numbers — with evidence distribution and activity-by-hour.

![Dashboard](01_dashboard.jpg)

### 2. AI Investigation Assistant (grounded, cited evidence)
A natural-language question retrieves only the matching records and shows each
cited source `[R<id>]` — grounded retrieval, not a database dump.

![AI Assistant](02_ai_assistant.jpg)

### 3. Suspicious Activity Detection
Rule-based findings with risk level, reason, method and drill-down to evidence —
including the high-traffic unknown number +919700000000.

![Suspicious findings](03_suspicious_findings.jpg)

### 4. Entity Relationship Graph
Interactive network: cyan owner hub, blue known contacts, red high-traffic
unknown number; sized by interaction volume, with an entity inspector.

![Entity graph](04_entity_graph.jpg)

### 5. Evidence Upload & Integrity (SHA-256)
Chain-of-custody table showing the SHA-256 hash, record count and parse status;
originals are preserved unaltered.

![Evidence upload](05_evidence_upload.jpg)

### 6. Timeline Reconstruction
All 477 time-stamped events merged chronologically, one lane per type, with
filters and export.

![Timeline](06_timeline.jpg)

### 7. Investigation Report
One-click professional PDF (case details, integrity, stats, findings,
relationships, AI summary) — facts kept separate from AI interpretation.

![Reports](07_reports.jpg)
