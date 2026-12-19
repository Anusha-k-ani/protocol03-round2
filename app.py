"""NoticeWise Flask application."""
from __future__ import annotations

import json
import os
import sqlite3
import uuid
from datetime import date, datetime
from contextlib import contextmanager
from functools import wraps

from flask import Flask, Response, jsonify, render_template, request, send_file
from werkzeug.utils import secure_filename

from engine import (
    ALLOWED_EXT,
    NoticeError,
    build_ics,
    compare_notices,
    google_calendar_url,
    priority_for,
    process_notice,
    sha256_file,
)

ROOT = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(ROOT, "uploads")
DATA_DIR = os.path.join(ROOT, "data")
SAMPLE_DIR = os.path.join(ROOT, "samples")
DB_PATH = os.path.join(DATA_DIR, "noticewise.db")

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(DATA_DIR, exist_ok=True)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 15 * 1024 * 1024


@contextmanager
def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with db() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS notices (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                original_filename TEXT NOT NULL,
                stored_path TEXT NOT NULL,
                mime TEXT,
                category TEXT,
                extraction_method TEXT,
                extracted_text TEXT,
                pages_json TEXT,
                summary_json TEXT,
                file_hash TEXT,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS dates (
                id TEXT PRIMARY KEY,
                notice_id TEXT NOT NULL,
                date TEXT NOT NULL,
                end_date TEXT,
                raw TEXT,
                label TEXT,
                category TEXT,
                description TEXT,
                evidence TEXT,
                page INTEGER,
                confidence TEXT,
                needs_verification INTEGER,
                verification_reasons TEXT,
                user_verified INTEGER DEFAULT 0,
                completed INTEGER DEFAULT 0,
                FOREIGN KEY(notice_id) REFERENCES notices(id) ON DELETE CASCADE
            );
            CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY,
                notice_id TEXT NOT NULL,
                text TEXT NOT NULL,
                source TEXT,
                page INTEGER,
                deadline TEXT,
                date_id TEXT,
                completed INTEGER DEFAULT 0,
                completed_at TEXT,
                FOREIGN KEY(notice_id) REFERENCES notices(id) ON DELETE CASCADE
            );
            """
        )


def row_to_dict(row: sqlite3.Row | None) -> dict | None:
    return dict(row) if row else None


def notice_payload(notice_id: str) -> dict | None:
    with db() as conn:
        notice = row_to_dict(conn.execute("SELECT * FROM notices WHERE id=?", (notice_id,)).fetchone())
        if not notice:
            return None
        dates = [dict(r) for r in conn.execute("SELECT * FROM dates WHERE notice_id=? ORDER BY date", (notice_id,))]
        tasks = [dict(r) for r in conn.execute("SELECT * FROM tasks WHERE notice_id=? ORDER BY completed, text", (notice_id,))]
    notice["pages"] = json.loads(notice.pop("pages_json") or "[]")
    notice["summary"] = json.loads(notice.pop("summary_json") or "{}")
    for item in dates:
        item["needs_verification"] = bool(item["needs_verification"])
        item["user_verified"] = bool(item["user_verified"])
        item["completed"] = bool(item["completed"])
        item["verification_reasons"] = json.loads(item["verification_reasons"] or "[]")
        item["priority"] = priority_for(item["date"])
        item["google_url"] = google_calendar_url({
            "date": item["date"],
            "end_date": item["end_date"],
            "label": item["label"],
            "description": item["description"],
        })
    for task in tasks:
        task["completed"] = bool(task["completed"])
    notice["dates"] = dates
    notice["tasks"] = tasks
    notice["file_url"] = f"/api/notices/{notice_id}/file"
    return notice


def find_notice_by_hash(file_hash: str) -> str | None:
    with db() as conn:
        row = conn.execute("SELECT id FROM notices WHERE file_hash=? ORDER BY created_at DESC LIMIT 1", (file_hash,)).fetchone()
    return row["id"] if row else None


def save_processed(result: dict, original_filename: str, stored_path: str, mime: str) -> str:
    notice_id = str(uuid.uuid4())
    now = datetime.now().isoformat(timespec="seconds")
    with db() as conn:
        conn.execute(
            """INSERT INTO notices
               (id, title, original_filename, stored_path, mime, category, extraction_method,
                extracted_text, pages_json, summary_json, file_hash, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                notice_id, result["title"], original_filename, stored_path, mime, result["category"],
                result["extraction_method"], result["text"], json.dumps(result["pages"]),
                json.dumps(result["summary"]), result["file_hash"], now,
            ),
        )
        for item in result["dates"]:
            conn.execute(
                """INSERT INTO dates
                   (id, notice_id, date, end_date, raw, label, category, description, evidence, page,
                    confidence, needs_verification, verification_reasons, user_verified, completed)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,0)""",
                (
                    item["id"], notice_id, item["date"], item.get("end_date"), item["raw"], item["label"],
                    item["category"], item["description"], item["evidence"], item["page"], item["confidence"],
                    int(item["needs_verification"]), json.dumps(item.get("verification_reasons") or []), 0,
                ),
            )
        for task in result["tasks"]:
            conn.execute(
                """INSERT INTO tasks (id, notice_id, text, source, page, deadline, date_id, completed)
                   VALUES (?,?,?,?,?,?,?,0)""",
                (task["id"], notice_id, task["text"], task["source"], task["page"], task.get("deadline"), task.get("date_id")),
            )
    return notice_id


def api_error(message: str, status: int = 400):
    return jsonify({"ok": False, "error": message}), status


def parse_iso(value, allow_empty: bool = False) -> str | None:
    text = "" if value is None else str(value).strip()
    if not text:
        if allow_empty:
            return None
        raise ValueError("Enter dates as YYYY-MM-DD.")
    try:
        datetime.strptime(text, "%Y-%m-%d")
    except ValueError:
        raise ValueError("Enter dates as YYYY-MM-DD.") from None
    return text


def handle_errors(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except NoticeError as exc:
            return api_error(str(exc), 400)
        except Exception:
            app.logger.exception("NoticeWise request failed")
            return api_error("Something went wrong while processing this notice.", 500)
    return wrapper


@app.route("/")
def index():
    return render_template("index.html")


@app.get("/api/health")
def health():
    return jsonify({"ok": True, "app": "NoticeWise"})


@app.get("/api/samples")
def samples():
    items = []
    labels = {
        "exam_registration.pdf": "Exam registration · digital PDF",
        "exam_timetable.pdf": "Exam timetable · digital PDF",
        "fee_payment.pdf": "Fee payment · digital PDF",
        "document_verification.pdf": "Document verification · digital PDF",
        "exam_registration_scanned.pdf": "Exam registration · scanned PDF",
        "fee_payment_photo.png": "Fee payment · photographed notice",
        "document_verification.jpg": "Document verification · photo",
    }
    if os.path.isdir(SAMPLE_DIR):
        for name in sorted(os.listdir(SAMPLE_DIR)):
            if os.path.splitext(name)[1].lower() in ALLOWED_EXT:
                items.append({"filename": name, "label": labels.get(name, name)})
    return jsonify({"ok": True, "samples": items})


@app.post("/api/notices")
@handle_errors
def upload_notice():
    if "file" not in request.files:
        return api_error("Choose a PDF or image notice to upload.")
    file = request.files["file"]
    if not file or not file.filename:
        return api_error("No file was selected.")
    filename = secure_filename(file.filename)
    ext = os.path.splitext(filename)[1].lower()
    if ext not in ALLOWED_EXT:
        return api_error("Unsupported file type. Upload a PDF, JPG, JPEG or PNG notice.")
    stored = f"{uuid.uuid4().hex}{ext}"
    path = os.path.join(UPLOAD_DIR, stored)
    file.save(path)
    existing = find_notice_by_hash(sha256_file(path))
    if existing:
        os.remove(path)
        return jsonify({"ok": True, "duplicate": True, "notice": notice_payload(existing)})
    result = process_notice(path, filename)
    notice_id = save_processed(result, filename, path, file.mimetype or "")
    return jsonify({"ok": True, "notice": notice_payload(notice_id)})


@app.post("/api/notices/sample/<path:filename>")
@handle_errors
def process_sample(filename: str):
    safe = os.path.basename(filename)
    path = os.path.join(SAMPLE_DIR, safe)
    if not os.path.isfile(path):
        return api_error("Sample notice not found.", 404)
    ext = os.path.splitext(safe)[1].lower()
    stored = f"{uuid.uuid4().hex}{ext}"
    dest = os.path.join(UPLOAD_DIR, stored)
    with open(path, "rb") as src, open(dest, "wb") as out:
        out.write(src.read())
    existing = find_notice_by_hash(sha256_file(dest))
    if existing:
        os.remove(dest)
        return jsonify({"ok": True, "duplicate": True, "notice": notice_payload(existing)})
    result = process_notice(dest, safe)
    notice_id = save_processed(result, safe, dest, "")
    return jsonify({"ok": True, "notice": notice_payload(notice_id)})


@app.get("/api/notices")
def list_notices():
    with db() as conn:
        rows = [dict(r) for r in conn.execute(
            "SELECT id, title, original_filename, category, extraction_method, created_at FROM notices ORDER BY created_at DESC"
        )]
    return jsonify({"ok": True, "notices": rows})


@app.get("/api/notices/<notice_id>")
def get_notice(notice_id: str):
    payload = notice_payload(notice_id)
    if not payload:
        return api_error("Notice not found.", 404)
    return jsonify({"ok": True, "notice": payload})


@app.patch("/api/notices/<notice_id>")
def update_notice(notice_id: str):
    data = request.get_json(silent=True) or {}
    with db() as conn:
        if not conn.execute("SELECT id FROM notices WHERE id=?", (notice_id,)).fetchone():
            return api_error("Notice not found.", 404)
        if "title" in data:
            title = str(data.get("title") or "").strip()
            if not title:
                return api_error("Title cannot be empty.")
            conn.execute("UPDATE notices SET title=? WHERE id=?", (title[:200], notice_id))
        for item in data.get("dates") or []:
            date_id = item.get("id")
            row = conn.execute("SELECT id FROM dates WHERE id=? AND notice_id=?", (date_id, notice_id)).fetchone()
            if not row:
                return api_error("Date not found.", 404)
            fields, values = [], []
            try:
                if "date" in item:
                    fields.append("date=?")
                    values.append(parse_iso(item.get("date")))
                if "end_date" in item:
                    fields.append("end_date=?")
                    values.append(parse_iso(item.get("end_date"), allow_empty=True))
            except ValueError as exc:
                return api_error(str(exc))
            if "label" in item:
                label = str(item.get("label") or "").strip()
                if not label:
                    return api_error("Date label cannot be empty.")
                fields.append("label=?")
                values.append(label[:160])
            if "description" in item:
                fields.append("description=?")
                values.append(str(item.get("description") or "").strip()[:500])
            if fields:
                fields.extend(["user_verified=?", "needs_verification=?"])
                values.extend([1, 0])
                values.append(date_id)
                conn.execute(f"UPDATE dates SET {', '.join(fields)} WHERE id=?", values)
                if "date" in item:
                    conn.execute("UPDATE tasks SET deadline=? WHERE date_id=?", (parse_iso(item.get("date")), date_id))
        for task in data.get("tasks") or []:
            task_id = task.get("id")
            row = conn.execute("SELECT id FROM tasks WHERE id=? AND notice_id=?", (task_id, notice_id)).fetchone()
            if not row:
                return api_error("Task not found.", 404)
            if "text" in task:
                text = str(task.get("text") or "").strip()
                if not text:
                    return api_error("Task text cannot be empty.")
                conn.execute("UPDATE tasks SET text=? WHERE id=?", (text[:400], task_id))
    return jsonify({"ok": True, "notice": notice_payload(notice_id)})


@app.get("/api/notices/<notice_id>/file")
def get_notice_file(notice_id: str):
    with db() as conn:
        row = conn.execute("SELECT stored_path, original_filename FROM notices WHERE id=?", (notice_id,)).fetchone()
    if not row or not os.path.isfile(row["stored_path"]):
        return api_error("Original file not found.", 404)
    return send_file(row["stored_path"], download_name=row["original_filename"])


@app.delete("/api/notices/<notice_id>")
def delete_notice(notice_id: str):
    with db() as conn:
        row = conn.execute("SELECT stored_path FROM notices WHERE id=?", (notice_id,)).fetchone()
        if not row:
            return api_error("Notice not found.", 404)
        conn.execute("DELETE FROM tasks WHERE notice_id=?", (notice_id,))
        conn.execute("DELETE FROM dates WHERE notice_id=?", (notice_id,))
        conn.execute("DELETE FROM notices WHERE id=?", (notice_id,))
    if row["stored_path"] and os.path.isfile(row["stored_path"]):
        os.remove(row["stored_path"])
    return jsonify({"ok": True})


@app.get("/api/dashboard")
def dashboard():
    today = date.today().isoformat()
    with db() as conn:
        notices = [dict(r) for r in conn.execute(
            "SELECT id, title, category, extraction_method, created_at FROM notices ORDER BY created_at DESC LIMIT 6"
        )]
        dates = [dict(r) for r in conn.execute(
            """SELECT d.*, n.title AS notice_title FROM dates d
               JOIN notices n ON n.id = d.notice_id
               WHERE d.category != 'reference'
               ORDER BY d.date"""
        )]
        tasks = [dict(r) for r in conn.execute(
            """SELECT t.*, n.title AS notice_title FROM tasks t
               JOIN notices n ON n.id = t.notice_id
               WHERE t.completed = 0 ORDER BY t.deadline IS NULL, t.deadline LIMIT 8"""
        )]
        counts = {
            "notices": conn.execute("SELECT COUNT(*) FROM notices").fetchone()[0],
            "pending_tasks": conn.execute("SELECT COUNT(*) FROM tasks WHERE completed=0").fetchone()[0],
            "completed_tasks": conn.execute("SELECT COUNT(*) FROM tasks WHERE completed=1").fetchone()[0],
            "needs_verification": conn.execute(
                "SELECT COUNT(*) FROM dates WHERE needs_verification=1 AND user_verified=0 AND category != 'reference'"
            ).fetchone()[0],
        }
    upcoming, overdue = [], []
    for item in dates:
        item["needs_verification"] = bool(item["needs_verification"])
        item["user_verified"] = bool(item["user_verified"])
        item["completed"] = bool(item["completed"])
        item["priority"] = priority_for(item["date"])
        if item["completed"]:
            continue
        if item["date"] < today:
            overdue.append(item)
        else:
            upcoming.append(item)
    reminders = [d for d in upcoming if d["priority"] in {"today", "urgent", "soon"}][:6]
    return jsonify({
        "ok": True,
        "counts": counts,
        "recent_notices": notices,
        "upcoming": upcoming[:8],
        "overdue": overdue[:6],
        "pending_tasks": tasks,
        "reminders": reminders,
    })


@app.get("/api/deadlines")
def deadlines():
    status = request.args.get("status", "all")
    today = date.today().isoformat()
    with db() as conn:
        dates = [dict(r) for r in conn.execute(
            """SELECT d.*, n.title AS notice_title FROM dates d
               JOIN notices n ON n.id = d.notice_id
               WHERE d.category != 'reference'
               ORDER BY d.date"""
        )]
        tasks = [dict(r) for r in conn.execute(
            """SELECT t.*, n.title AS notice_title FROM tasks t
               JOIN notices n ON n.id = t.notice_id
               ORDER BY t.completed, t.deadline IS NULL, t.deadline"""
        )]
    items = []
    for item in dates:
        item["completed"] = bool(item["completed"])
        item["needs_verification"] = bool(item["needs_verification"])
        item["user_verified"] = bool(item["user_verified"])
        item["priority"] = priority_for(item["date"])
        bucket = "completed" if item["completed"] else ("overdue" if item["date"] < today else "upcoming")
        item["status"] = bucket
        if status in {"all", bucket}:
            items.append(item)
    for task in tasks:
        task["completed"] = bool(task["completed"])
    return jsonify({"ok": True, "deadlines": items, "tasks": tasks})


@app.patch("/api/tasks/<task_id>")
def update_task(task_id: str):
    data = request.get_json(silent=True) or {}
    fields, values = [], []
    if "completed" in data:
        completed = 1 if data.get("completed") else 0
        fields.extend(["completed=?", "completed_at=?"])
        values.extend([completed, datetime.now().isoformat(timespec="seconds") if completed else None])
    if "text" in data:
        text = str(data.get("text") or "").strip()
        if not text:
            return api_error("Task text cannot be empty.")
        fields.append("text=?")
        values.append(text[:400])
    if not fields:
        return api_error("Nothing to update.")
    values.append(task_id)
    with db() as conn:
        cur = conn.execute(f"UPDATE tasks SET {', '.join(fields)} WHERE id=?", values)
        if cur.rowcount == 0:
            return api_error("Task not found.", 404)
        row = dict(conn.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone())
    row["completed"] = bool(row["completed"])
    return jsonify({"ok": True, "task": row})


@app.patch("/api/dates/<date_id>")
def update_date(date_id: str):
    data = request.get_json(silent=True) or {}
    fields = []
    values = []
    if "completed" in data:
        fields.append("completed=?")
        values.append(1 if data["completed"] else 0)
    if "user_verified" in data:
        fields.append("user_verified=?")
        values.append(1 if data["user_verified"] else 0)
    try:
        if "date" in data:
            fields.append("date=?")
            values.append(parse_iso(data.get("date")))
        if "end_date" in data:
            fields.append("end_date=?")
            values.append(parse_iso(data.get("end_date"), allow_empty=True))
    except ValueError as exc:
        return api_error(str(exc))
    if "label" in data:
        label = str(data.get("label") or "").strip()
        if not label:
            return api_error("Date label cannot be empty.")
        fields.append("label=?")
        values.append(label[:160])
    if not fields:
        return api_error("Nothing to update.")
    values.append(date_id)
    with db() as conn:
        cur = conn.execute(f"UPDATE dates SET {', '.join(fields)} WHERE id=?", values)
        if cur.rowcount == 0:
            return api_error("Date not found.", 404)
        if "date" in data:
            conn.execute("UPDATE tasks SET deadline=? WHERE date_id=?", (parse_iso(data.get("date")), date_id))
        row = dict(conn.execute("SELECT * FROM dates WHERE id=?", (date_id,)).fetchone())
    row["completed"] = bool(row["completed"])
    row["user_verified"] = bool(row["user_verified"])
    row["needs_verification"] = bool(row["needs_verification"])
    return jsonify({"ok": True, "date": row})


@app.get("/api/calendar")
def calendar():
    with db() as conn:
        dates = [dict(r) for r in conn.execute(
            """SELECT d.*, n.title AS notice_title FROM dates d
               JOIN notices n ON n.id = d.notice_id
               WHERE d.category != 'reference'
               ORDER BY d.date"""
        )]
    for item in dates:
        item["completed"] = bool(item["completed"])
        item["needs_verification"] = bool(item["needs_verification"])
        item["user_verified"] = bool(item["user_verified"])
        item["priority"] = priority_for(item["date"])
        item["kind"] = "deadline" if "deadline" in (item["category"] or "") or item["category"] == "deadline" else (
            "examination" if item["category"] == "examination" else (
                "event" if item["category"] in {"event", "date_range", "start_date", "end_date"} else "academic"
            )
        )
        item["google_url"] = google_calendar_url({
            "date": item["date"], "end_date": item["end_date"], "label": f"{item['label']}: {item['notice_title']}",
            "description": item["description"],
        })
    return jsonify({"ok": True, "events": dates})


def _events_for_export(ids: list[str] | None = None) -> list[dict]:
    with db() as conn:
        if ids:
            q = ",".join("?" * len(ids))
            rows = conn.execute(
                f"""SELECT d.*, n.title AS notice_title FROM dates d
                    JOIN notices n ON n.id = d.notice_id
                    WHERE d.id IN ({q}) AND d.category != 'reference'""",
                ids,
            )
        else:
            rows = conn.execute(
                """SELECT d.*, n.title AS notice_title FROM dates d
                   JOIN notices n ON n.id = d.notice_id
                   WHERE d.category != 'reference' ORDER BY d.date"""
            )
        events = []
        for row in rows:
            item = dict(row)
            events.append({
                "id": item["id"],
                "date": item["date"],
                "end_date": item["end_date"],
                "title": f"{item['label']} — {item['notice_title']}",
                "label": item["label"],
                "description": f"{item['description']} | Source: {item['raw']} | Page {item['page']}",
                "category": item["category"],
            })
    return events


@app.get("/api/calendar/export.ics")
def export_all_ics():
    ids = request.args.get("ids")
    selected = [x for x in ids.split(",") if x] if ids else None
    ics = build_ics(_events_for_export(selected), "NoticeWise Academic Calendar")
    return Response(
        ics,
        mimetype="text/calendar",
        headers={"Content-Disposition": "attachment; filename=noticewise-calendar.ics"},
    )


@app.get("/api/dates/<date_id>/export.ics")
def export_one_ics(date_id: str):
    events = _events_for_export([date_id])
    if not events:
        return api_error("Date not found.", 404)
    ics = build_ics(events, "NoticeWise")
    return Response(
        ics,
        mimetype="text/calendar",
        headers={"Content-Disposition": f"attachment; filename=noticewise-{date_id[:8]}.ics"},
    )


@app.get("/api/compare")
def compare():
    a = request.args.get("a")
    b = request.args.get("b")
    if not a or not b:
        return api_error("Choose two notices to compare.")
    left, right = notice_payload(a), notice_payload(b)
    if not left or not right:
        return api_error("One of the notices was not found.", 404)
    result = compare_notices(
        {"title": left["title"], "plain_text": left["extracted_text"], "dates": left["dates"], "tasks": left["tasks"]},
        {"title": right["title"], "plain_text": right["extracted_text"], "dates": right["dates"], "tasks": right["tasks"]},
    )
    return jsonify({"ok": True, "left": {"id": left["id"], "title": left["title"]}, "right": {"id": right["id"], "title": right["title"]}, "comparison": result})


@app.errorhandler(413)
def too_large(_e):
    return api_error("File is larger than 15 MB. Please upload a smaller notice.", 413)


init_db()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5050"))
    hosted = bool(os.environ.get("PORT"))
    app.run(
        host=os.environ.get("HOST", "0.0.0.0" if hosted else "127.0.0.1"),
        port=port,
        debug=os.environ.get("FLASK_DEBUG", "0" if hosted else "1") == "1",
    )
