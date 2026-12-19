"""Generate original sample academic notices for NoticeWise demos."""
from __future__ import annotations

import os

import fitz
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "samples")

NOTICES = {
    "exam_registration.pdf": {
        "title": "NOTICE: B.Tech Semester Examination Registration",
        "ref": "RIT/COE/2026/184",
        "issued": "18 December 2026",
        "body": [
            "All B.Tech students of Semesters 3, 5 and 7 are hereby informed that registration for the End Semester Examinations is open.",
            "Students must register for the examination on the student portal.",
            "The last date for examination registration is 12 January 2027.",
            "The examination fee is Rs. 1,800. Students must pay the examination fee on or before 15 January 2027.",
            "A late fee of Rs. 500 will apply if payment is made after 15 January 2027 and on or before 18 January 2027.",
            "Students who fail to register and pay the fee shall not be allowed to appear for the examination.",
            "Admit cards will be available for download from 28 January 2027. Students must carry the admit card and college ID card to the examination hall.",
            "The examinations will commence on 03 February 2027.",
            "Students are advised to read the examination instructions uploaded on the portal.",
        ],
    },
    "exam_timetable.pdf": {
        "title": "END SEMESTER EXAMINATION TIMETABLE",
        "ref": "RIT/COE/2026/191",
        "issued": "22 December 2026",
        "body": [
            "The timetable for B.Tech Semester 5 End Semester Examinations is published below.",
            "Engineering Mathematics paper will be held on 03 February 2027.",
            "Operating Systems paper will be held on 05 February 2027.",
            "Computer Networks paper will be held on 08 February 2027.",
            "Software Engineering paper will be held on 10 February 2027.",
            "Practical examinations will be conducted from 12 February 2027 to 16 February 2027.",
            "Students must report to the examination hall 30 minutes before the start of each paper.",
            "Students must carry their admit card and college ID card. Mobile phones are not permitted.",
        ],
    },
    "fee_payment.pdf": {
        "title": "NOTICE: Semester Fee Payment",
        "ref": "RIT/ACC/2026/077",
        "issued": "16 December 2026",
        "body": [
            "All MCA and B.Tech students are informed that the even semester tuition fee payment window is open.",
            "Students must pay the semester fee of Rs. 62,000 through the accounts portal.",
            "The last date for fee payment without fine is 10 January 2027.",
            "A late fine of Rs. 1,000 will be charged from 11 January 2027 to 20 January 2027.",
            "Students who do not pay the fee by 20 January 2027 will not be permitted to register for examinations.",
            "After payment, students must download the fee receipt and keep it for verification.",
            "Scholarship students must submit the scholarship sanction letter to the accounts office on or before 08 January 2027.",
        ],
    },
    "document_verification.pdf": {
        "title": "NOTICE: Document Verification for Newly Admitted Students",
        "ref": "RIT/ADM/2026/052",
        "issued": "14 December 2026",
        "body": [
            "Newly admitted MCA students must complete document verification at the admissions office.",
            "Document verification will be conducted from 05 January 2027 to 09 January 2027.",
            "The last date to complete document verification is 09 January 2027.",
            "Students must bring original marksheets, transfer certificate, migration certificate, Aadhaar card and passport-size photographs.",
            "Students must also upload scanned copies of these documents on the admissions portal on or before 07 January 2027.",
            "Candidates who fail to complete verification by the last date may have their admission cancelled.",
            "The orientation programme for newly admitted students will be held on 12 January 2027.",
        ],
    },
}


def _font(size: int):
    for path in (
        "/System/Library/Fonts/Supplemental/Times New Roman.ttf",
        "/System/Library/Fonts/Supplemental/Georgia.ttf",
        "/Library/Fonts/Times New Roman.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
    ):
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def write_pdf(path: str, notice: dict) -> None:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.draw_rect(fitz.Rect(0, 0, 595, 78), color=(0.12, 0.28, 0.22), fill=(0.12, 0.28, 0.22))
    page.insert_text((36, 34), "RIVERSIDE INSTITUTE OF TECHNOLOGY", fontsize=14, color=(1, 1, 1), fontname="times-bold")
    page.insert_text((36, 54), "Office of Academic Affairs  |  Sample notice for demonstration only", fontsize=9, color=(0.9, 0.93, 0.9), fontname="times-roman")
    page.insert_text((36, 108), notice["title"], fontsize=13, fontname="times-bold")
    page.insert_text((36, 128), f"Ref: {notice['ref']}", fontsize=10, fontname="times-roman")
    page.insert_text((360, 128), f"Date: {notice['issued']}", fontsize=10, fontname="times-roman")
    y = 160
    for para in notice["body"]:
        rect = fitz.Rect(36, y, 559, y + 70)
        page.insert_textbox(rect, para, fontsize=11, fontname="times-roman", align=0)
        y += 62
    page.insert_text((36, 760), "Sd/-", fontsize=11, fontname="times-italic")
    page.insert_text((36, 778), "Controller of Examinations / Academic Office", fontsize=10, fontname="times-roman")
    page.insert_text((36, 808), "This is an original sample notice created for the NoticeWise hackathon demo. Not an official college circular.", fontsize=8, fontname="times-italic")
    doc.save(path)
    doc.close()


def pdf_to_scanned(pdf_path: str, out_pdf: str, out_png: str | None = None) -> None:
    src = fitz.open(pdf_path)
    page = src[0]
    pix = page.get_pixmap(dpi=180, alpha=False)
    img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    img = img.convert("L").convert("RGB")
    if out_png:
        img.save(out_png, format="PNG")
    scan = fitz.open()
    rect = fitz.Rect(0, 0, 595, 842)
    sp = scan.new_page(width=595, height=842)
    tmp = out_pdf + ".png"
    img.save(tmp)
    sp.insert_image(rect, filename=tmp)
    scan.save(out_pdf)
    scan.close()
    src.close()
    os.remove(tmp)


def write_image_notice(path: str, notice: dict) -> None:
    img = Image.new("RGB", (1240, 1754), "white")
    draw = ImageDraw.Draw(img)
    draw.rectangle((0, 0, 1240, 150), fill=(31, 71, 56))
    draw.text((50, 40), "RIVERSIDE INSTITUTE OF TECHNOLOGY", fill="white", font=_font(36))
    draw.text((50, 95), "Sample notice for demonstration only", fill=(220, 230, 224), font=_font(22))
    draw.text((50, 190), notice["title"], fill=(20, 20, 20), font=_font(30))
    draw.text((50, 240), f"Ref: {notice['ref']}          Date: {notice['issued']}", fill=(40, 40, 40), font=_font(22))
    y = 300
    body_font = _font(24)
    for para in notice["body"]:
        words = para.split()
        line = ""
        for word in words:
            trial = (line + " " + word).strip()
            if draw.textlength(trial, font=body_font) < 1120:
                line = trial
            else:
                draw.text((50, y), line, fill=(20, 20, 20), font=body_font)
                y += 36
                line = word
        if line:
            draw.text((50, y), line, fill=(20, 20, 20), font=body_font)
            y += 52
    draw.text((50, 1620), "Sd/-  Academic Office", fill=(20, 20, 20), font=_font(22))
    img.save(path)


def main() -> None:
    os.makedirs(OUT, exist_ok=True)
    for name, notice in NOTICES.items():
        write_pdf(os.path.join(OUT, name), notice)
    pdf_to_scanned(
        os.path.join(OUT, "exam_registration.pdf"),
        os.path.join(OUT, "exam_registration_scanned.pdf"),
    )
    write_image_notice(os.path.join(OUT, "fee_payment_photo.png"), NOTICES["fee_payment.pdf"])
    write_image_notice(os.path.join(OUT, "document_verification.jpg"), NOTICES["document_verification.pdf"])
    # JPEG path: rewrite png as jpeg
    Image.open(os.path.join(OUT, "document_verification.jpg")).convert("RGB").save(
        os.path.join(OUT, "document_verification.jpg"), quality=90
    )
    print("Wrote sample notices to", OUT)


if __name__ == "__main__":
    main()
