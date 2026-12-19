# NoticeWise Round 2 submission pack

Challenge: **CV-P03-011** · Academic Notice Understanding & Deadline Assistant  
Protocol: PROTOCOL 03 · Round 2 · Submit by **6:00 PM IST, 19 December 2026**

## Paste-ready description

NoticeWise converts college notices (digital PDF, scanned PDF, JPG, JPEG, PNG) into a plain-English summary, classified dates, an action checklist, and a downloadable calendar. Digital PDFs use direct text extraction. Scans and photos use Tesseract OCR. Dates are parsed with rules, issue dates are not treated as student deadlines, and ambiguous dates are flagged for verification against the original notice. The dashboard shows the next deadline countdown, same-day clashes, a mobile calendar agenda, a shareable student brief, and source highlighting.

## Links

- GitHub: https://github.com/Anusha-k-ani/protocol03-round2
- Live demo: https://noticewise.onrender.com
- Hosting note: Render Free plan. The URL stays the same. After idle, the first open can take about a minute while the instance wakes. Uploaded notices are stored on the instance and reset if it restarts; the sample buttons reprocess the original files.
- Local app: http://127.0.0.1:5050
- Demo video: `demo/noticewise-demo.mp4`

## Access and testing instructions

```powershell
python -m pip install -r requirements.txt
python make_samples.py
python app.py
```

Open http://127.0.0.1:5050

Tesseract OCR must be installed for scanned PDFs and images. On Windows, NoticeWise also looks in `C:\Program Files\Tesseract-OCR\` if `tesseract` is not on PATH.

```powershell
python -m unittest tests.test_engine -v
```

## Short demonstration

1. Open Upload and process `exam_registration.pdf`.
2. Show extracted text, summary, 12 January 2027 registration deadline, 15 January 2027 fee deadline, and the checklist.
3. Open the original notice and verify a date.
4. Export `.ics`.
5. Repeat with `exam_registration_scanned.pdf` and `fee_payment_photo.png` to show OCR.

The recorded walkthrough is `demo/noticewise-demo.mp4`.

## AI disclosure

This project was built with AI-assisted coding support. Document processing, OCR, date extraction, checklist generation and calendar export run locally in this repository.
