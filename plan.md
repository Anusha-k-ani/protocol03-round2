# NoticeWise — Round 2 Build Plan

**Challenge:** CV-P03-011 · Academic Notice Understanding & Deadline Assistant  
**Protocol:** PROTOCOL 03 · HOSTILE TAKEOVER · Round 2 live build  
**Window:** 19 December 2026 · 12:00 PM – 6:00 PM IST · Submit by **6:00 PM IST**  
**Repo:** `protocol03-round2`

This plan is written from the three attached documents:

1. Challenge brief **CV-P03-011**
2. Round 2 live-build rules (scoring, fair play, submission)
3. The same Round 2 rules page (second screenshot)

---

## 1. What this project is

College notices are long, formal, and packed with dates and actions. Students miss registration, fee, exam, and document deadlines because they have to hunt through the circular.

**Mission:** build a working solution that converts a PDF or image notice into:

- a concise, easy-to-understand summary
- detected deadlines
- an actionable checklist
- a student dashboard with calendar export

**Product name in this repo:** NoticeWise  
**Tagline:** Read less. Act on time.

**Target users**

- College students (admissions, exams, registrations)
- Educational institutions
- Student support / help desks / academic offices

**Hard constraints from the brief**

- Built from scratch for this hackathon
- Use sample documents only
- Verify ambiguous dates against the original notice
- Demonstrate a working prototype within six hours
- Any suitable stack is allowed; suggested stack is HTML/CSS, Python, SQLite, Tesseract OCR, rule-based date/text processing

---

## 2. Minimum required functionality (Core MVP)

These six items are the pass/fail core. Everything else is extra.

| # | Requirement | What “done” looks like |
| --- | --- | --- |
| 1 | Upload a notice as PDF or image | Accept PDF, scanned PDF, JPG, JPEG, PNG (college circular, exam notice, registration) |
| 2 | Extract text | Use direct PDF text extraction when the file has a real text layer. Use OCR (Tesseract) for images and scanned notices |
| 3 | Plain-English summary | Key points, required actions, and instructions. Do not invent facts |
| 4 | Detect important dates and ranges | Registration deadline, exam date, fee date, document window. Rule-based parsing |
| 5 | Actionable checklist | Real student actions from the notice: register, pay fee, upload documents, carry admit card |
| 6 | Student dashboard + calendar export | Show summary, dates, checklist. Export `.ics` and/or Google Calendar |

**Expected workflow**

`Upload (PDF/Image) → Extract (OCR/PDF) → Summarize (Plain English) → Detect Dates → Checklist (Tasks) → Calendar (Export)`

**Illustrative demo scenario from the brief**

A notice contains `Registration Deadline: 10 Jan` and `Examination Date: 15 Jan`. The app should surface those two dates, write a short summary, generate a checklist (register, pay fee, keep admit card, check exam instructions), and add both events to a calendar.

Our sample notices use 2027 dates so the demo stays realistic on 19 December 2026. Judges care about the same flow, not the illustrative 10/15 Jan labels.

---

## 3. Round 2 scoring — what judges actually score

| Criterion | Weight | How NoticeWise should prove it |
| --- | --- | --- |
| Functionality and completeness | 25% | Live upload of digital PDF, scanned PDF, and photo. Summary, dates, checklist, calendar all appear from real extracted text |
| Technical execution | 20% | Digital vs OCR branch, file validation, SQLite persistence, `.ics` export, error handling |
| Problem-solving effectiveness | 15% | Formal notice becomes plain English actions and deadlines a student can act on |
| Innovation and creativity | 10% | Date verification, issue-date vs deadline distinction, compare two notice versions, Tamil summary view, in-app reminders |
| UI/UX and usability | 10% | Clean student dashboard, readable summary/dates/checklist, mobile nav, open-original to verify |
| Practical feasibility and impact | 5% | Runs locally, no paid API, easy setup, useful for students and offices |
| Adaptability and Classified Protocol | 15% | The assigned CV-P03-011 concept was built from scratch inside the Round 2 window |

**Total: 100%**

---

## 4. Submission requirements (by 6:00 PM IST)

Submit:

- A functional prototype
- An accessible GitHub repository with source code
- A working deployment link where applicable
- A brief description
- Access and testing instructions
- A short demonstration of the core functionality

**Fair play**

- Any technology stack, open-source libraries, and legally licensed resources are allowed
- Disclose relevant AI use and be prepared to explain the implementation
- Previously completed projects cannot be entered as new work
- Late entries may be excluded
- Plagiarism, fraud, unauthorized collaboration, or a protocol violation may lead to disqualification

**What judges should be able to do in 3–5 minutes**

1. Open the app
2. Process a digital exam registration notice
3. See extracted text, summary, deadlines, checklist
4. Open the original and verify a date
5. Export calendar
6. Repeat with a scanned PDF or photo to prove OCR

---

## 5. Recommended stack

Chosen for a six-hour build, local demo, and the suggested guidance.

| Layer | Choice | Why |
| --- | --- | --- |
| Frontend | HTML, CSS, vanilla JavaScript | Fast, no build step, easy to demo |
| Backend | Python Flask | Simple API + file upload |
| Database | SQLite | Persistence without a server |
| Digital PDF text | PyMuPDF | Direct extraction when a text layer exists |
| OCR | Tesseract | Required for scanned PDFs and photos |
| Images | Pillow | Preprocess scans before OCR |
| Dates | regex + `datetime` + context rules | Brief asks for rule-based parsing |
| Calendar | `.ics` download + Google Calendar URL | Works with ICS / Google Calendar as the brief asks |
| Samples | `make_samples.py` | Original sample notices only |

**Optional enhancements from the brief (only after MVP is solid)**

- Bilingual summaries (English and Tamil)
- Advanced NLP / LLM summarization — skip if no reliable local/API setup; disclosure required
- Reminders / notifications for upcoming deadlines — in-app reminders are enough for the demo

**Do not spend Round 2 time on**

- User accounts, email/SMS, mobile apps
- Paid OCR or paid LLM APIs unless they already work
- Rewriting a working app in Django/React just because the brief listed Django as a suggestion

---

## 6. Architecture

```
Browser (dashboard / upload / notice / deadlines / calendar / compare)
        │
        ▼
Flask routes in app.py
        │
        ├── save upload
        ├── call engine.process_notice()
        └── persist to SQLite (data/noticewise.db)
                │
                ▼
engine.py
  1. sniff file type (PDF / JPEG / PNG)
  2. if PDF page has usable text → PyMuPDF
     else render page / open image → Tesseract OCR
  3. unwrap and clean text
  4. extract dates and ranges with regex
  5. classify each date from surrounding sentence
  6. flag ambiguous dates for student verification
  7. extract must/shall/should actions into a checklist
  8. write extractive plain-English summary
  9. build .ics events (skip issue/reference dates)
```

**Design rules that protect the demo**

- Never hardcode sample answers. Sample buttons must process the real files.
- Do not treat every date as a deadline. `Date: 18 December 2026` on the letterhead is an issue date.
- If the year is missing, or `03/04/2027` could be DD/MM or MM/DD, mark the date **verify against the original**.
- OCR is the fallback. Digital PDFs should stay on the direct-text path so the demo is fast and accurate.
- Summaries stay extractive. If a fact is not in the notice, it does not appear in the summary.

---

## 7. File map

| Path | Responsibility |
| --- | --- |
| `app.py` | Flask app, upload, SQLite, dashboard APIs, `.ics` export |
| `engine.py` | Extraction, OCR, dates, checklist, summary, ICS, compare |
| `templates/index.html` | App shell and navigation |
| `static/js/app.js` | Screens and API calls |
| `static/css/app.css` | Student dashboard styling |
| `make_samples.py` | Generates original demo notices |
| `samples/` | Digital PDFs, scanned PDF, photographed notices |
| `tests/test_engine.py` | Runnable checks for extraction, OCR, dates, ICS, rejects |
| `docs/JUDGING.md` | Requirement → code map and demo script |
| `README.md` | Setup, run, AI disclosure, demo flow |
| `plan.md` | This plan |

**Sample set**

- `exam_registration.pdf` — digital PDF
- `exam_timetable.pdf` — digital PDF with date range
- `fee_payment.pdf` — digital PDF
- `document_verification.pdf` — digital PDF with verification window
- `exam_registration_scanned.pdf` — scanned PDF (OCR)
- `fee_payment_photo.png` — photographed notice (OCR)
- `document_verification.jpg` — photo (OCR)

---

## 8. Current status in this workspace

Code for NoticeWise is already in the repo from the Round 2 window (commits today from 12:49 PM IST onward). This plan still lists the full build so the product can be finished, explained, and demonstrated.

**Already present**

- Upload + sample processing
- Digital PDF extraction
- OCR fallback in code
- Summary, dates, checklist, dashboard, calendar, `.ics`, Google Calendar links
- SQLite persistence
- Tamil summary view, compare, in-app reminders, date verification
- Original sample notices and engine tests
- README and judging map

**Local demo status after finishing work on this machine**

- Python packages from `requirements.txt` are installed
- Tesseract OCR 5.4 is installed at `C:\Program Files\Tesseract-OCR\`
- Engine tests passed, including scanned PDF and photo OCR
- App ran at `http://127.0.0.1:5050` and the digital PDF, scanned PDF, photo, original-file, dashboard, and `.ics` flow worked
- `python3` is not available on this Windows machine; README uses `python`
- GitHub push / deployment link still need a live check before 6:00 PM IST
- Remaining source/docs commits are listed in section 15

---

## 9. Build phases

Use these phases if finishing the existing app **or** rebuilding. Freeze new features once MVP works.

### Phase 0 — Environment (20 min)

1. Create/activate a virtualenv if needed.
2. Install Python deps:

   ```powershell
   python -m pip install -r requirements.txt
   ```

3. Install Tesseract for Windows and confirm:

   ```powershell
   tesseract --version
   ```

   If `tesseract` is missing, install UB Mannheim Tesseract OCR, add it to PATH, then reopen the terminal.

4. Generate samples if `samples/` is empty:

   ```powershell
   python make_samples.py
   ```

5. Run engine checks:

   ```powershell
   python -m unittest tests.test_engine -v
   ```

   Digital PDF, scanned PDF, image OCR, ICS, and reject tests must pass. OCR tests fail until Tesseract is installed.

**Exit:** `python app.py` starts on `http://127.0.0.1:5050`

**Commit:** none. Environment setup is local only. Do not commit `.venv`, installed packages, or Tesseract.

### Phase 1 — Upload and extraction (60–75 min)

1. Accept PDF / JPG / JPEG / PNG only. Reject empty, corrupt, password-protected, and oversized files with a clear error.
2. For each PDF page: if usable character count is high enough, use PyMuPDF text; otherwise rasterize and OCR.
3. For images: OCR the photo.
4. Show extracted source text on the notice screen so judges can see it is real.
5. Record extraction method: `digital`, `ocr`, or `mixed`.

**Exit:** digital `exam_registration.pdf` extracts without OCR. `exam_registration_scanned.pdf` and `fee_payment_photo.png` extract with OCR.

**Commit C1** after this exit:

```text
Add NoticeWise extraction engine, OCR fallback, and sample notices.
```

Files: `.gitignore`, `requirements.txt`, `engine.py`, `make_samples.py`, `samples/*`, `tests/test_engine.py`, `data/.gitkeep`, `uploads/.gitkeep`

### Phase 2 — Summary, dates, checklist (75–90 min)

1. Plain-English summary covering: what the notice is about, who must act, what to do, important dates, consequences.
2. Detect date formats common in Indian academic notices:
   - `12 January 2027`, `January 12, 2027`
   - `03/02/2027`, `2027-02-03`
   - ranges: `from 05 January 2027 to 09 January 2027`, `12 February 2027 to 16 February 2027`
3. Classify dates from nearby words: registration, fee, exam, document, event, start/end, deadline.
4. Keep letterhead `Date:` as a reference date.
5. Flag missing year and ambiguous numeric dates.
6. Build checklist from sentences with must / shall / should / required to / advised to.
7. Convert those sentences into short student actions. Drop pure consequence sentences (`shall not be allowed`).

**Exit:** exam registration sample shows 12 Jan 2027 registration deadline, 15 Jan 2027 fee deadline, 3 Feb 2027 exam start, and a register/pay/carry/read checklist.

**Commit C2** if Phase 2 lands after C1 as its own slice:

```text
Add notice summary, date detection, and action checklist.
```

If Phases 1 and 2 ship together in `engine.py`, keep them in **C1** and skip C2. Then use later commits only for real summary fixes.

### Phase 3 — Dashboard, persistence, calendar (60 min)

1. SQLite tables: notices, dates, tasks.
2. Dashboard: counts, upcoming deadlines, pending tasks, recent notices, dates that need verification.
3. Notice detail: summary, dates with evidence + page, checklist, original file link, source text.
4. Task complete / reopen.
5. Month calendar of notice dates.
6. Export one date or all dates as `.ics`. Google Calendar link per event.
7. Do not export issue/reference dates as student events.

**Exit:** after processing a sample, refresh the page and the notice is still there. Download `.ics` and open it.

**Commit C3** backend:

```text
Add Flask API, SQLite persistence, and calendar export.
```

Files: `app.py`

**Commit C4** frontend, only after the UI can complete the MVP flow:

```text
Add NoticeWise dashboard, upload, deadlines, and calendar UI.
```

Files: `templates/index.html`, `static/js/app.js`, `static/css/app.css`

### Phase 4 — Optional scoring extras (30–40 min, only if MVP is green)

Do these only after Phases 1–3 work on a live upload:

- Tamil summary tab (translated view of extracted facts)
- Compare two processed notices when a circular is reissued
- In-app reminders for dates due today / in 3 days / in 7 days
- Mobile bottom navigation
- Duplicate-file detection by SHA-256

If time is short, skip extras. Core MVP is 25% functionality plus technical execution; extras mainly feed the 10% innovation bucket.

**Commit C5** only if at least one extra is demo-ready:

```text
Add Tamil summary, notice compare, and in-app reminders.
```

If extras already shipped inside C1–C4, skip C5. Commit later extras only as small follow-ups, for example:

```text
Add Compare to the mobile navigation.
```

### Phase 5 — Demo hardening (30–45 min)

1. Process all sample files once, end to end.
2. Open original file beside extracted dates.
3. Mark one ambiguous date as verified, if the sample produces one.
4. Export `.ics`.
5. Confirm mobile layout at a phone width.
6. Confirm README run steps match this Windows machine (`python`, not only `python3`).
7. Confirm AI disclosure is in the README.

**Commit C6** docs, after the live demo path is written down:

```text
Add setup instructions and judging map.
```

Files: `README.md`, `docs/JUDGING.md`

**Commit C7** only for demo-blocking fixes found while hardening:

```text
Fix <the failing demo step>.
```

One fix, one commit. Do not mix README edits, CSS tweaks, and engine changes in the same commit.

### Phase 6 — Submission pack (before 6:00 PM IST)

Prepare:

- Working local prototype
- GitHub repo with source
- README: install, Tesseract, run, tests, demo flow, AI disclosure
- Short demo video or live walkthrough of core functionality
- Deployment link if you host it; otherwise make local run instructions exact
- Known limitations: OCR depends on image quality; date rules can miss unusual wording; Tamil view is a translated fact summary

**Commit C8** last source commit before push:

```text
Add Round 2 build plan and remaining demo notes.
```

Files: `plan.md`, plus any final README access notes. Then push `main` to GitHub. Do not commit the SQLite database, uploaded files, or `.env`.

---

## 10. Remaining work from now

Local environment, tests, and the live demo have been run on this Windows machine. Still left before submit:

1. Commit remaining docs and demo-blocking fixes using the commit plan in section 15
2. Push GitHub if asked, write access instructions, record/submit the demo before **6:00 PM IST**

Do not start a rewrite. Do not add LLM summarization this late unless the extractive summary is already failing the brief.

---

## 11. Demo script (3–5 minutes)

**Problem (20s)**  
College notices are long and formal. Students miss deadlines because the important dates are buried in the circular.

**Digital PDF (90s)**  
Open Upload. Process `exam_registration.pdf`. Show:

- extraction method = digital
- extracted source text contains the real registration lines
- summary in plain English
- registration deadline 12 January 2027
- fee deadline 15 January 2027
- checklist: register, pay fee, carry admit card, read exam instructions

Open the original. Point at the same dates.

**Calendar (30s)**  
Export `.ics`. Say it can be added to ICS / Google Calendar.

**OCR (60s)**  
Process `exam_registration_scanned.pdf` or `fee_payment_photo.png`. Show extraction method = OCR and that dates still appear.

**Trust (30s)**  
If a date is flagged, open the original and mark it verified. Say: ambiguous dates are flagged because the brief asks students to verify against the original notice.

**Close (20s)**  
NoticeWise turns a notice into a summary, deadlines, checklist, and calendar, locally, with sample documents only.

---

## 12. Test checklist before submit

- [ ] Digital PDF upload works
- [ ] Scanned PDF uses OCR and returns text
- [ ] Photo/JPG/PNG uses OCR and returns text
- [ ] Summary does not invent fees, dates, or actions
- [ ] Registration / exam / fee dates are detected and labelled
- [ ] Date ranges are detected
- [ ] Issue date is not shown as a student deadline
- [ ] Checklist items come from the notice text
- [ ] Dashboard shows the processed notice after refresh
- [ ] `.ics` downloads and contains the deadlines
- [ ] Unsupported `.txt` and empty files are rejected
- [ ] README tells a judge how to run the app on this machine
- [ ] AI use is disclosed
- [ ] GitHub repo is accessible
- [ ] Submission is in before 6:00 PM IST

---

## 13. Risks and fallbacks

| Risk | Fallback |
| --- | --- |
| Tesseract not installed | Install it. Without OCR, scanned notices fail the brief |
| OCR misreads a date | Show extracted text + “verify against original” |
| Unusual date wording | Flag for verification; do not invent a date |
| Deployment blocked | Demo locally; README must include exact run steps |
| Time collapse after 5:15 PM IST | Stop features. Submit working MVP, README, demo |

---

## 14. Success definition

The project succeeds when a judge can upload a real sample notice and, without a canned answer, see:

1. extracted text
2. a plain-English summary
3. important dates
4. an actionable checklist
5. a dashboard
6. a calendar export

and can repeat that on both a digital PDF and a scanned/photo notice before the Round 2 deadline.

---

## 15. Phase-by-phase commit plan

Judges will open the GitHub history. Each commit should be one finished slice of the brief, with a message that says why the slice exists.

### Commit rules

- Commit only when that phase exit check is true.
- One phase, one commit. Split backend and UI if they land separately.
- Message style: imperative, specific. `Add Flask API, SQLite persistence, and calendar export.`
- Never commit `data/*.db`, `uploads/*` files, `.venv/`, or secrets.
- Do not rewrite history after push. Fix forward with a new commit.
- Do not squash the Round 2 story into one giant commit at 5:50 PM IST.

### Target sequence if building from a clean tree

| Commit | Phase | When to commit | Message | Main files |
| --- | --- | --- | --- | --- |
| C0 | 0 Environment | Never | No commit | local install only |
| C1 | 1 Extraction | Digital PDF + OCR samples extract real text | `Add NoticeWise extraction engine, OCR fallback, and sample notices.` | `engine.py`, `make_samples.py`, `samples/`, `tests/test_engine.py`, `requirements.txt`, `.gitignore` |
| C2 | 2 Summary / dates / checklist | Exam sample shows dates and checklist | `Add notice summary, date detection, and action checklist.` | `engine.py`, `tests/test_engine.py` |
| C3 | 3 Backend | Upload persists and `.ics` downloads | `Add Flask API, SQLite persistence, and calendar export.` | `app.py` |
| C4 | 3 UI | Dashboard shows summary, dates, checklist, calendar | `Add NoticeWise dashboard, upload, deadlines, and calendar UI.` | `templates/index.html`, `static/js/app.js`, `static/css/app.css` |
| C5 | 4 Extras | At least one extra works in the demo | `Add Tamil summary, notice compare, and in-app reminders.` | engine, API, UI files touched by the extra |
| C6 | 5 Docs | README run steps match the demo | `Add setup instructions and judging map.` | `README.md`, `docs/JUDGING.md` |
| C7 | 5 Hardening | A live demo step was broken and is now fixed | `Fix <failing demo step>.` | only the files for that fix |
| C8 | 6 Submission | Plan and last access notes are in the repo | `Add Round 2 build plan and remaining demo notes.` | `plan.md`, `README.md` if needed |

If C1 already includes summary, dates, and checklist, skip C2. If extras already shipped in C1–C4, skip C5.

### Commands for each commit

Run from `C:\aman\hackathon-protocol\protocol03-round2`. Stage only the files listed for that commit.

```powershell
git status
git add <files for this commit>
git commit -m "Commit message from the table."
git status
```

Push only after the demo works, or after a docs/fix commit that judges need:

```powershell
git push origin main
```

### What this repo already committed today

These commits already exist on `main` and `origin/main`. Do not recreate them.

| Time IST | Hash | Phase covered | Message |
| --- | --- | --- | --- |
| 12:49 | `60a9b61` | 1 + 2 | `Add NoticeWise extraction engine, OCR fallback, and sample notices.` |
| 12:50 | `17f5eb8` | 3 backend | `Add Flask API, SQLite persistence, and calendar export.` |
| 12:50 | `60b96cb` | 3 UI | `Add NoticeWise dashboard, upload, deadlines, and calendar UI.` |
| 12:53 | `c9000ce` | 5 docs | `Add setup instructions and judging map.` |
| 12:58 | `ce7c76a` | 5 hardening | `Improve notice summary audience text.` |
| 12:58 | `9398b4d` | 5 docs | `Update setup instructions.` |
| 13:00 | `9979ad8` | 5 hardening | `Show notice summary dates in plain language.` |
| 13:10 | `2783679` | 4 extras | `Add Compare to the mobile navigation.` |

C1 absorbed Phase 2, so there is no separate summary commit. Extras mostly landed inside the first four commits. The later commits are small demo fixes, which is the right pattern for the rest of the afternoon.

### Remaining commits from now until 6:00 PM IST

The live demo needed a Windows Tesseract path fallback and README `python` commands. Commit these slices:

| Order | When | Message | Files |
| --- | --- | --- | --- |
| R1 | After the Windows OCR path fallback is in place | `Fix Windows OCR path for scanned notices.` | `engine.py` |
| R2 | After README is checked on this Windows machine | `Update Windows run instructions for the Round 2 demo.` | `README.md` |
| R3 | After this plan is updated with demo status | `Add Round 2 build plan and phase commit plan.` | `plan.md` |
| R4 | Skip unless judging notes change after the demo | `Update judging map after the live demo.` | `docs/JUDGING.md` |

### What not to commit

- `data/noticewise.db`
- files inside `uploads/` except `.gitkeep`
- screenshots of the phone docs unless judges ask for them
- generated `__pycache__`
- a last-minute rewrite commit named `final` or `done`

### Push check before submit

```powershell
git status
git log --oneline origin/main..HEAD
git push origin main
```

`git status` should be clean. The GitHub repo should show the phase commits above, the README, and `plan.md`. Then submit the prototype, repo link, access instructions, and short demo before **6:00 PM IST**.
