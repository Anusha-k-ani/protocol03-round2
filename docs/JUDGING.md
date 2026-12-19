# NoticeWise judging map

## Requirement checklist

| Requirement | Where it is implemented |
| --- | --- |
| Upload PDF / scanned PDF / JPG / JPEG / PNG | Upload screen, `/api/notices` |
| Direct PDF text extraction | `engine.extract_document` |
| OCR fallback for scans and images | Tesseract in `engine._ocr_image` |
| Plain-English summary | `engine.summarise` |
| Date and range detection | `engine.extract_dates` |
| Do not treat every date as a deadline | Issue dates marked `reference` |
| Ambiguous dates flagged | `needs_verification` + verify button |
| Actionable checklist from notice text | `engine.extract_tasks` |
| Dashboard | `/` dashboard route |
| Calendar export `.ics` | `/api/calendar/export.ics` |
| Persistence | SQLite `data/noticewise.db` |
| Sample documents only | `samples/` original notices |
| Built from scratch for Round 2 | New NoticeWise codebase |

## Scoring

| Criterion | Weight | Demo proof |
| --- | --- | --- |
| Functionality and completeness | 25% | Upload → extract → summary → dates → checklist → calendar |
| Technical execution | 20% | Digital vs OCR branch, validation, SQLite, ICS |
| Problem-solving effectiveness | 15% | Formal notice becomes actions and deadlines |
| Innovation and creativity | 10% | Verification, comparison, Tamil summary view, reminders |
| UI/UX and usability | 10% | Dashboard, mobile nav, source evidence |
| Practical feasibility and impact | 5% | Local, no paid API, easy to run |
| Adaptability and Classified Protocol | 15% | Built the assigned CV-P03-011 concept from scratch in the Round 2 window |

## 3–5 minute script

NoticeWise solves a simple student problem: college notices are long, formal, and full of dates. Students miss deadlines because they have to hunt through the circular.

I upload a real sample examination registration notice. NoticeWise extracts the actual PDF text, not a canned answer. It writes a plain-English summary, lists the registration deadline of 12 January 2027 and the fee deadline of 15 January 2027, and turns the instructions into a checklist: register, pay, carry the admit card, read the exam instructions.

I open the original notice and verify those dates. Then I export an `.ics` file.

Next I upload a scanned PDF and a photographed fee notice. Because those files have no usable text layer, NoticeWise switches to Tesseract OCR and still extracts the same kind of deadlines.

If a date is ambiguous, the app asks the student to verify it against the original. That is intentional.

## Known limitations

- OCR quality depends on image clarity.
- Date classification is rule-based, so unusual wording may need verification.
- Tamil output is a translated view of extracted facts, not a full Tamil NLP model.
- Reminders are in-app, not SMS or email.
