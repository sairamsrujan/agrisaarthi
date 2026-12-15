"""Saved diagnoses and the expert desk, in one SQLite file (data/agrisaarthi.db).

History: every diagnosis is kept with its photo, so the farmer can look back.
Expert desk: uncertain cases the farmer sends to an agronomist, who can reply (use-case diagram).
"""
import json
import sqlite3
import uuid
from datetime import datetime

from .config import path

PHOTOS = path("data/photos")

SCHEMA = """
CREATE TABLE IF NOT EXISTS diagnoses (
    id TEXT PRIMARY KEY, time TEXT, language TEXT, label TEXT, status TEXT,
    confidence REAL, result TEXT);
CREATE TABLE IF NOT EXISTS expert_requests (
    id TEXT PRIMARY KEY, diagnosis_id TEXT, time TEXT, note TEXT,
    status TEXT DEFAULT 'waiting', reply TEXT, replied_at TEXT);
"""


def connect():
    file = path("data/agrisaarthi.db")
    file.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(file)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    return db


def now():
    return datetime.now().isoformat(timespec="seconds")


def save_diagnosis(photo, language, result):
    """Store the photo and the result (without the heatmap image). Returns the new id."""
    number = datetime.now().strftime("%y%m%d") + "-" + uuid.uuid4().hex[:6].upper()
    PHOTOS.mkdir(parents=True, exist_ok=True)
    photo.save(PHOTOS / f"{number}.jpg", quality=90)
    kept = {k: v for k, v in result.items() if k != "heatmap"}
    with connect() as db:
        db.execute("INSERT INTO diagnoses VALUES (?, ?, ?, ?, ?, ?, ?)",
                   (number, now(), language, result["label"], result["status"], result["confidence"], json.dumps(kept)))
    return number


def history(limit=50):
    with connect() as db:
        rows = db.execute("SELECT d.*, e.id AS request_id, e.status AS request_status, e.reply AS expert_reply "
                          "FROM diagnoses d "
                          "LEFT JOIN expert_requests e ON e.diagnosis_id = d.id ORDER BY d.time DESC LIMIT ?",
                          (limit,)).fetchall()
    return [{**{k: r[k] for k in ("id", "time", "language", "label", "status", "confidence", "request_id",
                                    "request_status", "expert_reply")}, "result": json.loads(r["result"])} for r in rows]


def get_diagnosis(number):
    with connect() as db:
        r = db.execute("SELECT * FROM diagnoses WHERE id = ?", (number,)).fetchone()
    return None if r is None else {**dict(r), "result": json.loads(r["result"])}


def ask_expert(diagnosis_id, note=""):
    with connect() as db:
        if not db.execute("SELECT 1 FROM diagnoses WHERE id = ?", (diagnosis_id,)).fetchone():
            return None
        old = db.execute("SELECT id FROM expert_requests WHERE diagnosis_id = ?", (diagnosis_id,)).fetchone()
        if old:
            return old["id"]
        number = "EX-" + uuid.uuid4().hex[:6].upper()
        db.execute("INSERT INTO expert_requests (id, diagnosis_id, time, note) VALUES (?, ?, ?, ?)",
                   (number, diagnosis_id, now(), note[:500]))
    return number


def expert_requests(status=None):
    query = ("SELECT e.*, d.label, d.confidence, d.language FROM expert_requests e "
             "JOIN diagnoses d ON d.id = e.diagnosis_id")
    with connect() as db:
        rows = db.execute(query + (" WHERE e.status = ?" if status else "") + " ORDER BY e.time DESC",
                          (status,) if status else ()).fetchall()
    return [dict(r) for r in rows]


def reply(request_id, text):
    with connect() as db:
        changed = db.execute("UPDATE expert_requests SET status = 'answered', reply = ?, replied_at = ? WHERE id = ?",
                             (text[:2000], now(), request_id)).rowcount
    return changed == 1
