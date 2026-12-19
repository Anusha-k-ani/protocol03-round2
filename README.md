# NoticeWise

Academic Notice Understanding & Deadline Assistant  
PROTOCOL 03 · Round 2 · Challenge **CV-P03-011**

NoticeWise converts college notices (digital PDF, scanned PDF, JPG, JPEG, PNG) into a plain-English summary, classified dates, an action checklist, and a downloadable calendar.

- GitHub: https://github.com/Anusha-k-ani/protocol03-round2
- Live demo: https://noticewise.onrender.com
- Submission pack: [SUBMISSION.md](SUBMISSION.md)
- Demo video: [demo/noticewise-demo.mp4](demo/noticewise-demo.mp4)

## Run

```bash
python -m pip install -r requirements.txt
python make_samples.py
python app.py
```

Open [http://127.0.0.1:5050](http://127.0.0.1:5050)

Tesseract OCR must be installed for scanned PDFs and images:

```bash
tesseract --version
```

On Windows, install [Tesseract OCR](https://github.com/UB-Mannheim/tesseract/wiki). NoticeWise also looks in `C:\Program Files\Tesseract-OCR\` if `tesseract` is not on PATH.

## What it does

1. Upload a notice or process an original sample.
2. Extract text directly from digital PDFs. Use OCR only when a page has no usable text.
3. Summarise the notice in plain English without inventing facts.
4. Detect dates, classify them, and flag ambiguous dates for verification.
5. Build a checklist from instructions that actually appear in the notice.
6. Track tasks and deadlines, then export `.ics` files.
7. Edit or delete a processed notice, share a WhatsApp-ready brief, hear the summary, and jump from a date to the source sentence.

## Stack

- Frontend: HTML, CSS, JavaScript
- Backend: Python Flask
- Database: SQLite
- PDF text: PyMuPDF
- OCR: Tesseract
- Date logic: regular expressions, `datetime`, and context rules

No paid APIs are required. Summaries are extractive and rule-based.

## Tests

```bash
python -m unittest tests.test_engine -v
```

## AI disclosure

This project was built with AI-assisted coding support. Document processing, OCR, date extraction, checklist generation and calendar export are implemented in this repository and run locally.

## Demo flow

1. Open Upload and process `exam_registration.pdf`.
2. Show extracted text, summary, 12 January 2027 registration deadline, checklist.
3. Open the original file and verify a date.
4. Export `.ics`.
5. Repeat with `exam_registration_scanned.pdf` and `fee_payment_photo.png` to show OCR.
