# TRACEINTEL — Demo & Presentation Script

A ready-to-run walkthrough for your PBL demonstration / viva. Timed for **~8–10
minutes**. Everything here runs on the bundled synthetic dataset — no real
evidence, no internet required (the AI *answer* text is the only online part).

---

## One-line pitch (say this first)

> "TRACEINTEL is an AI-powered digital forensics platform. An investigator uploads
> a phone extraction report, and we verify its integrity, organize thousands of
> records, surface suspicious patterns, rebuild a timeline, map who's connected to
> whom, and let the investigator *ask questions in plain English* — with every
> answer backed by the actual evidence."

---

## Pre-demo checklist (do this 5 minutes before)

1. **Launch the app** (from the `traceintel/` folder):
   ```powershell
   .\.venv\Scripts\Activate.ps1
   streamlit run app.py
   ```
   Opens at <http://localhost:8501>.
2. Make sure a case with data exists. If starting fresh:
   - **Investigations → Create case** (e.g. `TI-2026-001`, "Operation Nightfall").
   - **Evidence Upload → Load sample dataset** (ingests 568 records).
3. **Suspicious Activity → Run detection** once (so findings are ready to show).
4. *(Optional)* Add a Gemini key to `.env` for live AI answers. Without it, the AI
   tab still **retrieves and shows the evidence** — explain that this is the
   grounding layer working; the key only adds the written summary.
5. Zoom browser to ~100–110% so the dark UI fills the screen.

---

## The walkthrough (scene by scene)

Each scene: **click** → **say** → **point to**.

### 1. Overview Dashboard  *(45s)*
- **Click:** Overview.
- **Say:** "Everything on this dashboard is computed live from the database — no
  hardcoded numbers. 568 evidence records, 320 messages, 120 calls, and it's
  already flagging 3 unknown numbers."
- **Point to:** the *Activity by hour* chart. "Notice the shaded band — that's the
  22:00–04:00 window we treat as unusual. There's real activity there."

### 2. Investigations (Case Management)  *(30s)*
- **Click:** Investigations.
- **Say:** "Every investigation is its own case. Evidence, findings, and the AI are
  all scoped to the selected case, so two cases never bleed into each other."

### 3. Evidence Upload — the forensic integrity story  *(60s)*  ⭐
- **Click:** Evidence Upload.
- **Say:** "This is what makes it *forensic*, not just a dashboard. When evidence
  is ingested we compute a **SHA-256 hash** and preserve the original file
  unaltered *before* we parse anything — so integrity can always be verified and
  we never modify source evidence."
- **Point to:** the chain-of-custody table showing the hash, record count, status.
- **Key line:** "We also don't overstate support — we parse JSON, CSV and this
  folder-style extraction; we don't pretend to crack every vendor's binary format."

### 4. Evidence Explorer  *(45s)*
- **Click:** Evidence Explorer → set Category to **Messages** → type `cash` in Search.
- **Say:** "Investigators can slice thousands of records instantly — by category,
  keyword, date range, risk. Each record keeps its original source, and you can
  inspect the raw JSON of any single record."
- **Point to:** the `bring cash, no bank transfer` message.

### 5. AI Investigation Assistant  *(90s)*  ⭐⭐ (the centerpiece)
- **Click:** AI Assistant → click the sample **"What happened between 10 PM and 4 AM?"**
- **Say:** "This is the core of the project. It does **not** dump the database into
  an AI. It parses the question into structured filters — here, a time window —
  retrieves only the matching records from this case, and answers *from those
  records*, citing each one as `[R<id>]`. Those citations are validated, so it
  can't cite evidence that doesn't exist."
- **Expand** the Evidence panel. "Every claim traces back to a real record. And if
  nothing matches, it says 'no evidence found' rather than inventing something."
- *(If no key:)* "Right now it's showing the retrieved evidence directly — that's
  the grounding layer. Add an API key and it writes the narrative on top."

**Copy-paste questions to try:**
```
What happened between 10 PM and 4 AM?
Show all messages exchanged with unknown numbers.
Find messages that mention cash or money.
Show the location history on 2025-10-06.
Who communicated most frequently with the device owner?
```

### 6. Timeline Reconstruction  *(45s)*
- **Click:** Timeline.
- **Say:** "All time-stamped activity — messages, calls, locations, incidents —
  merged into one chronological story. You can filter by type, contact, or date,
  and export it." 
- **Point to:** scroll to where `meet at the back entrance; keep low` is followed
  by `20 grams of weed, need buyer`. "You can watch the sequence of events unfold."

### 7. Suspicious Activity Detection  *(60s)*  ⭐
- **Click:** Suspicious Activity (findings already computed).
- **Say:** "A transparent rule-based engine — not a black box. 8 findings here."
- **Expand** the "Frequent contact with unknown number +919700000000" finding.
- **Say:** "Each finding shows its risk level, the reason, the detection method,
  and drills down to the exact supporting records. This number isn't in the
  contacts but exchanged 43 messages including 'bring cash' and 'do not bring your
  phone'. Crucially — these are **investigative leads, not proof of guilt**. The
  system never concludes someone is guilty."

### 8. Entity Relationship Graph  *(45s)*
- **Click:** Entity Graph.
- **Say:** "The whole communication network at a glance. The owner is the hub;
  blue nodes are known contacts; the **red node is a high-traffic unknown
  number**. Node size is interaction volume."
- **Do:** drag a node, then use the inspector to pick an entity and show its
  connections + evidence.

### 9. Investigation Report  *(45s)*
- **Click:** Reports → Generate PDF report → Download.
- **Say:** "One click produces a court-presentable PDF: case details, the SHA-256
  integrity record, statistics, timeline highlights, all findings, the entity
  analysis, and — kept in its **own clearly-labelled section** — the AI summary.
  Facts and AI interpretation never get mixed."
- **Open** the PDF to show the branded, professional layout.

**Close with:** "So from a raw extraction to a signed-off report, TRACEINTEL takes
an investigator through the entire workflow — and every number you saw came from
real processed evidence."

---

## Talking points — *why this is technically strong* (for Q&A)

- **Grounded RAG, done right.** Retrieval → cited synthesis → citation validation.
  We deliberately avoided the naive "send everything to the LLM" approach.
- **Forensic integrity.** SHA-256 on every upload, originals preserved, an audit
  trail — the things that separate a forensics tool from a CRUD app.
- **Nothing hardcoded.** Every statistic and finding is computed from the DB. Delete
  the data and the dashboard goes to zero.
- **Honest scope.** We state supported formats, label findings as leads, and the AI
  refuses to make legal conclusions.
- **Clean modular architecture.** A UI-agnostic service layer means five members
  built in parallel (see `TEAM_TASKS.md`) and everything is unit-testable.
- **We improved on the reference.** We audited the SIH prototype (`PROJECT_AUDIT.md`),
  fixed its broken media ingest, replaced its ungrounded AI, and ingested the data
  it ignored (locations, incidents, media).

---

## Likely viva questions & crisp answers

**Q: How is this different from just using ChatGPT on the data?**
A: We never hand the model the whole database. We retrieve only relevant records and
force cited, validated answers — so it can't hallucinate evidence, and every claim
is traceable.

**Q: How do you ensure evidence isn't tampered with?**
A: SHA-256 is computed the moment a file is ingested, and the original is stored
unaltered. Re-hashing later proves nothing changed.

**Q: Are your "suspicious" labels accusations?**
A: No — they're investigative leads from transparent heuristics, each with a stated
method and supporting records. The system explicitly makes no legal conclusions.

**Q: What are the limitations?**
A: It's synthetic test data; we parse JSON/CSV/folder extractions, not vendor binary
UFDR containers; timestamps are treated as recorded. We're upfront about all of this.

**Q: What did *you* build vs. reuse?**
A: We reused the sample dataset and the idea of a Gemini client. We independently
built the schema, integrity layer, grounded retrieval, timeline, anomaly engine,
graph, PDF report, and the whole UI. (Details in `PROJECT_AUDIT.md`.)

**Q: Could it scale to real cases?**
A: The architecture supports it — swap SQLite for Postgres, add vector search for
semantic retrieval, and the service layer stays the same.

---

## If something breaks (fallbacks)

- **No internet / AI error:** stay on the evidence panel — "the retrieval and
  grounding work offline; only the written summary needs the API."
- **Empty dashboard:** Evidence Upload → Load sample dataset, then re-run detection.
- **Port busy:** `streamlit run app.py --server.port 8502`.
- **Findings missing:** Suspicious Activity → Run detection.

---

## Suggested speaking order & timing

| Scene | Time | Priority |
|---|---|---|
| Pitch + Dashboard | 1:00 | must |
| Upload (SHA-256) | 1:00 | ⭐ must |
| AI Assistant | 1:30 | ⭐⭐ must |
| Suspicious Activity | 1:00 | ⭐ must |
| Entity Graph | 0:45 | high |
| Timeline | 0:45 | medium |
| Report (PDF) | 0:45 | high |
| Explorer + Cases | 1:00 | medium |
| Q&A | remainder | — |

If short on time, keep the ⭐ scenes (Upload, AI, Suspicious Activity, Report) and
mention the rest.
