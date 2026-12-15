"""CampusCare business operations.

Public, typed static methods are intentionally kept simple so GraftCode Gateway
can discover them and expose them as MCP tools without custom MCP wrappers.
"""

from __future__ import annotations

import json
import os
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path


_ROOT = Path(__file__).resolve().parent.parent
_DB_PATH = Path(os.environ.get("CAMPUSCARE_DB", str(_ROOT / "data" / "campuscare.sqlite3")))
_CATEGORIES = {"IT", "Facilities", "Academics", "Billing", "Student life"}
_STATUSES = {"Open", "In progress", "Resolved"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _days_ago(days: int) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")


def _connect() -> sqlite3.Connection:
    _DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(_DB_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("""
        CREATE TABLE IF NOT EXISTS tickets (
            id TEXT PRIMARY KEY,
            student_name TEXT NOT NULL,
            student_email TEXT NOT NULL,
            category TEXT NOT NULL,
            subject TEXT NOT NULL,
            description TEXT NOT NULL,
            status TEXT NOT NULL,
            priority TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)
    connection.execute("""
        CREATE TABLE IF NOT EXISTS replies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id TEXT NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
            author TEXT NOT NULL,
            message TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)
    if connection.execute("SELECT COUNT(*) FROM tickets").fetchone()[0] == 0:
        samples = [
            ("CC-8F21A4", "Maya Chen", "maya.chen@campus.edu", "IT", "Campus Wi-Fi keeps dropping in the library", "My laptop disconnects from CampusSecure every few minutes on the second floor of the library. It works fine elsewhere.", "Open", "Normal", 0),
            ("CC-6B19D2", "Ethan Brooks", "ethan.brooks@campus.edu", "Facilities", "Projector in Room 204 has a blue tint", "The projector in North Hall 204 has had a blue cast since Monday. The classroom PC is working normally.", "In progress", "Normal", 1),
            ("CC-4D73C8", "Priya Shah", "priya.shah@campus.edu", "Billing", "Question about my lab fee", "I noticed a lab fee on my student account and would like to know which course it is for.", "Resolved", "Normal", 3),
            ("CC-2A55E1", "Noah Williams", "noah.williams@campus.edu", "Academics", "Waitlist position hasn’t changed", "I have been on the waitlist for BIO 210 for two weeks. Is there a way to confirm my current position?", "Open", "Normal", 2),
        ]
        for ticket_id, name, email, category, subject, description, status, priority, days in samples:
            created = _days_ago(days)
            connection.execute(
                "INSERT INTO tickets VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (ticket_id, name, email, category, subject, description, status, priority, created, created),
            )
            connection.execute(
                "INSERT INTO replies (ticket_id, author, message, created_at) VALUES (?, ?, ?, ?)",
                (ticket_id, name, description, created),
            )
        connection.execute(
            "INSERT INTO replies (ticket_id, author, message, created_at) VALUES (?, ?, ?, ?)",
            ("CC-6B19D2", "Campus IT", "Thanks for reporting this. We’ve sent the room details to our AV team and will follow up when it’s fixed.", _days_ago(0)),
        )
        connection.execute(
            "INSERT INTO replies (ticket_id, author, message, created_at) VALUES (?, ?, ?, ?)",
            ("CC-4D73C8", "Student Accounts", "That charge is for the BIO 110 lab kit. We’ve added the course and kit details to your billing statement.", _days_ago(2)),
        )
    connection.commit()
    return connection


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False)


def _ticket_dict(row: sqlite3.Row) -> dict[str, object]:
    return {key: row[key] for key in row.keys()}


def _normalize_choice(value: str, allowed: set[str]) -> str:
    """Match a user or agent value against allowed options case-insensitively."""
    cleaned = " ".join(value.strip().replace("_", " ").split())
    return next((valid for valid in allowed if valid.lower() == cleaned.lower()), cleaned)


class HelpdeskService:
    """Typed operations for student support tickets and help articles."""

    @staticmethod
    def create_ticket(student_name: str, student_email: str, category: str, subject: str, description: str) -> str:
        """Create a support ticket and return its details as JSON."""
        name = student_name.strip()
        email = student_email.strip().lower()
        category_value = _normalize_choice(category, _CATEGORIES)
        subject_value = subject.strip()
        body = description.strip()
        if not name or len(name) > 100:
            return _json({"ok": False, "error": "Enter a name (up to 100 characters)."})
        if "@" not in email or len(email) > 160:
            return _json({"ok": False, "error": "Enter a valid campus email address."})
        if category_value not in _CATEGORIES:
            return _json({"ok": False, "error": "Choose a valid support category."})
        if not subject_value or len(subject_value) > 140:
            return _json({"ok": False, "error": "Add a subject (up to 140 characters)."})
        if not body or len(body) > 4000:
            return _json({"ok": False, "error": "Describe the issue (up to 4,000 characters)."})

        ticket_id = f"CC-{uuid.uuid4().hex[:6].upper()}"
        now = _now()
        with _connect() as db:
            db.execute(
                "INSERT INTO tickets VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (ticket_id, name, email, category_value, subject_value, body, "Open", "Normal", now, now),
            )
            db.execute(
                "INSERT INTO replies (ticket_id, author, message, created_at) VALUES (?, ?, ?, ?)",
                (ticket_id, name, body, now),
            )
            ticket = db.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
        return _json({"ok": True, "ticket": _ticket_dict(ticket)})

    @staticmethod
    def list_tickets(status: str = "", query: str = "") -> str:
        """List tickets, optionally filtering by status and a text query."""
        status_value = _normalize_choice(status, _STATUSES) if status.strip() else ""
        if status_value and status_value not in _STATUSES:
            return _json({"ok": False, "error": "Status must be Open, In progress, or Resolved."})
        search = f"%{query.strip()}%"
        sql = "SELECT * FROM tickets WHERE (? = '' OR status = ?) AND (? = '%%' OR subject LIKE ? OR student_name LIKE ? OR id LIKE ? OR category LIKE ?) ORDER BY updated_at DESC"
        with _connect() as db:
            rows = db.execute(sql, (status_value, status_value, search, search, search, search, search)).fetchall()
        return _json({"ok": True, "tickets": [_ticket_dict(row) for row in rows]})

    @staticmethod
    def get_ticket(ticket_id: str) -> str:
        """Return one ticket with its conversation, or an error if missing."""
        key = ticket_id.strip().upper()
        with _connect() as db:
            row = db.execute("SELECT * FROM tickets WHERE id = ?", (key,)).fetchone()
            if row is None:
                return _json({"ok": False, "error": "Ticket not found."})
            replies = db.execute(
                "SELECT author, message, created_at FROM replies WHERE ticket_id = ? ORDER BY id",
                (key,),
            ).fetchall()
        ticket = _ticket_dict(row)
        ticket["replies"] = [dict(reply) for reply in replies]
        return _json({"ok": True, "ticket": ticket})

    @staticmethod
    def add_reply(ticket_id: str, author: str, message: str) -> str:
        """Add a reply to an existing ticket conversation."""
        key, by, text = ticket_id.strip().upper(), author.strip(), message.strip()
        if not by or len(by) > 100 or not text or len(text) > 4000:
            return _json({"ok": False, "error": "Add an author and a message of up to 4,000 characters."})
        now = _now()
        with _connect() as db:
            exists = db.execute("SELECT id FROM tickets WHERE id = ?", (key,)).fetchone()
            if exists is None:
                return _json({"ok": False, "error": "Ticket not found."})
            db.execute(
                "INSERT INTO replies (ticket_id, author, message, created_at) VALUES (?, ?, ?, ?)",
                (key, by, text, now),
            )
            db.execute("UPDATE tickets SET updated_at = ? WHERE id = ?", (now, key))
        return HelpdeskService.get_ticket(key)

    @staticmethod
    def update_ticket_status(ticket_id: str, status: str) -> str:
        """Set a ticket status to Open, In progress, or Resolved."""
        key, value = ticket_id.strip().upper(), _normalize_choice(status, _STATUSES)
        if value not in _STATUSES:
            return _json({"ok": False, "error": "Status must be Open, In progress, or Resolved."})
        with _connect() as db:
            result = db.execute(
                "UPDATE tickets SET status = ?, updated_at = ? WHERE id = ?",
                (value, _now(), key),
            )
            if result.rowcount == 0:
                return _json({"ok": False, "error": "Ticket not found."})
        return HelpdeskService.get_ticket(key)

    @staticmethod
    def search_help_articles(query: str) -> str:
        """Search the campus help article library using a plain-language query."""
        articles = [
            {"id": "wifi", "category": "IT", "title": "Connect to campus Wi-Fi", "summary": "Use your student email and portal password to join CampusSecure. Forget old campus networks first if connection fails.", "keywords": "wifi wireless internet network password connect"},
            {"id": "password", "category": "IT", "title": "Reset your campus password", "summary": "Visit the account recovery page, verify your student email, then choose a new password. Contact IT if you no longer have access to your recovery email.", "keywords": "password account login reset access"},
            {"id": "classroom", "category": "Facilities", "title": "Report a classroom issue", "summary": "Include the building, room number, and a short description. For urgent safety concerns, call Campus Safety directly.", "keywords": "room classroom building facilities repair broken projector temperature"},
            {"id": "billing", "category": "Billing", "title": "Understand a tuition charge", "summary": "Open the student billing portal to view itemized charges and due dates. Include the term and charge name when contacting Student Accounts.", "keywords": "tuition fee billing payment charge refund account"},
            {"id": "registration", "category": "Academics", "title": "Resolve a registration hold", "summary": "Check the student portal for the hold owner and instructions. Contact that office with your student ID and the course you want to register for.", "keywords": "course registration enrollment hold class schedule"},
            {"id": "counseling", "category": "Student life", "title": "Find student wellbeing support", "summary": "Student Wellbeing offers confidential counseling appointments and same-day support during office hours. For immediate danger, contact local emergency services.", "keywords": "wellbeing counseling mental health support appointment"},
        ]
        terms = [term.lower() for term in query.split() if term.strip()]
        if terms:
            ranked = []
            for article in articles:
                haystack = f"{article['title']} {article['summary']} {article['keywords']}".lower()
                score = sum(1 for term in terms if term in haystack)
                if score:
                    ranked.append((score, article))
            articles = [article for _, article in sorted(ranked, key=lambda item: item[0], reverse=True)]
        return _json({"ok": True, "articles": articles[:5]})

    @staticmethod
    def get_dashboard_summary() -> str:
        """Return counts by ticket status and category for the dashboard."""
        with _connect() as db:
            total = db.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]
            by_status = db.execute("SELECT status, COUNT(*) AS count FROM tickets GROUP BY status").fetchall()
            by_category = db.execute("SELECT category, COUNT(*) AS count FROM tickets GROUP BY category").fetchall()
        status_counts = {status: 0 for status in sorted(_STATUSES)}
        status_counts.update({row["status"]: row["count"] for row in by_status})
        return _json({
            "ok": True,
            "total": total,
            "open": status_counts["Open"],
            "in_progress": status_counts["In progress"],
            "resolved": status_counts["Resolved"],
            "by_category": {row["category"]: row["count"] for row in by_category},
        })
