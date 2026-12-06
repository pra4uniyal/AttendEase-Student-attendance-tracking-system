"""
attendance.py
Attendance logic: marking, viewing, percentage calculation and reports.

Dates are always stored as text in YYYY-MM-DD format so they sort and
compare correctly inside SQLite.
"""

import csv
from datetime import date, datetime

from db import get_cursor

PRESENT = "Present"
ABSENT = "Absent"
MIN_PERCENTAGE = 75.0   # students below this are flagged as "Low"


# ----------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------
def validate_date(text, allow_future=True):
    """Check a YYYY-MM-DD string and return it normalised. Raises ValueError."""
    try:
        parsed = datetime.strptime((text or "").strip(), "%Y-%m-%d").date()
    except ValueError:
        raise ValueError("Date must be in YYYY-MM-DD format (e.g. 2025-01-31).")
    if not allow_future and parsed > date.today():
        raise ValueError("Attendance cannot be marked for a future date.")
    return parsed.isoformat()


def calc_percentage(present, total):
    """Attendance percentage rounded to 1 decimal (0 if there are no records)."""
    return round(present * 100.0 / total, 1) if total else 0.0


# ----------------------------------------------------------------------
# Marking attendance
# ----------------------------------------------------------------------
def mark_attendance(student_id, day, status):
    """Mark one student Present/Absent for a day (updates if already marked)."""
    mark_attendance_bulk([student_id], day, status)


def mark_attendance_bulk(student_ids, day, status):
    """Mark several students at once. Uses UPSERT so re-marking just updates."""
    if status not in (PRESENT, ABSENT):
        raise ValueError("Status must be 'Present' or 'Absent'.")
    day = validate_date(day, allow_future=False)
    with get_cursor(commit=True) as cur:
        cur.executemany(
            """
            INSERT INTO attendance (student_id, date, status) VALUES (?,?,?)
            ON CONFLICT(student_id, date) DO UPDATE SET status = excluded.status
            """,
            [(sid, day, status) for sid in student_ids],
        )


# ----------------------------------------------------------------------
# Viewing attendance
# ----------------------------------------------------------------------
def get_attendance_for_date(day, keyword=""):
    """
    Every student with their status on `day`.
    Status is None when attendance has not been marked yet.
    Optionally filtered by name / roll number.
    """
    like = f"%{(keyword or '').strip()}%"
    with get_cursor() as cur:
        cur.execute(
            """
            SELECT s.id, s.roll_no, s.name, s.course, a.status
            FROM students s
            LEFT JOIN attendance a ON a.student_id = s.id AND a.date = ?
            WHERE s.name LIKE ? OR s.roll_no LIKE ?
            ORDER BY s.roll_no
            """,
            (day, like, like),
        )
        return cur.fetchall()


def get_records(start, end, keyword="", status=""):
    """Attendance records between two dates (newest first), with filters."""
    like = f"%{(keyword or '').strip()}%"
    sql = """
        SELECT a.date, s.roll_no, s.name, s.course, a.status
        FROM attendance a
        JOIN students s ON s.id = a.student_id
        WHERE a.date BETWEEN ? AND ?
          AND (s.name LIKE ? OR s.roll_no LIKE ?)
    """
    params = [start, end, like, like]
    if status in (PRESENT, ABSENT):
        sql += " AND a.status = ?"
        params.append(status)
    sql += " ORDER BY a.date DESC, s.roll_no"
    with get_cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


# ----------------------------------------------------------------------
# Statistics
# ----------------------------------------------------------------------
def get_daily_stats(day):
    """
    Dashboard numbers for one day:
      total students, present, absent, unmarked and attendance percentage
      (present / total students * 100).
    """
    with get_cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM students")
        total = cur.fetchone()[0]
        cur.execute(
            "SELECT COALESCE(SUM(status='Present'),0), COALESCE(SUM(status='Absent'),0) "
            "FROM attendance WHERE date = ?",
            (day,),
        )
        present, absent = cur.fetchone()
    return {
        "total": total,
        "present": present,
        "absent": absent,
        "unmarked": max(total - present - absent, 0),
        "percentage": calc_percentage(present, total),
    }


def get_student_summary(start="0000-01-01", end="9999-12-31", keyword=""):
    """
    Per-student attendance summary between two dates.
    Returns a list of dicts: roll_no, name, course, total, present, absent,
    percentage, status ('Good' or 'Low').
    """
    like = f"%{(keyword or '').strip()}%"
    with get_cursor() as cur:
        cur.execute(
            """
            SELECT s.roll_no, s.name, s.course,
                   COUNT(a.id) AS total,
                   COALESCE(SUM(a.status = 'Present'), 0) AS present
            FROM students s
            LEFT JOIN attendance a
                   ON a.student_id = s.id AND a.date BETWEEN ? AND ?
            WHERE s.name LIKE ? OR s.roll_no LIKE ?
            GROUP BY s.id
            ORDER BY s.roll_no
            """,
            (start, end, like, like),
        )
        rows = cur.fetchall()

    summary = []
    for r in rows:
        pct = calc_percentage(r["present"], r["total"])
        summary.append({
            "roll_no": r["roll_no"],
            "name": r["name"],
            "course": r["course"],
            "total": r["total"],
            "present": r["present"],
            "absent": r["total"] - r["present"],
            "percentage": pct,
            "status": "Good" if pct >= MIN_PERCENTAGE else ("Low" if r["total"] else "No Data"),
        })
    return summary


def get_low_attendance():
    """Students whose overall attendance is below the minimum percentage."""
    return [s for s in get_student_summary() if s["status"] == "Low"]


def count_class_days(start, end):
    """Number of distinct days on which attendance was recorded in the range."""
    with get_cursor() as cur:
        cur.execute(
            "SELECT COUNT(DISTINCT date) FROM attendance WHERE date BETWEEN ? AND ?",
            (start, end),
        )
        return cur.fetchone()[0]


# ----------------------------------------------------------------------
# Reports
# ----------------------------------------------------------------------
def export_report_csv(path, summary, start, end):
    """Write the attendance summary to a CSV file (opens fine in Excel)."""
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["Attendance Report", f"{start} to {end}"])
        writer.writerow(["Generated on", datetime.now().strftime("%Y-%m-%d %H:%M")])
        writer.writerow([])
        writer.writerow(["Roll No", "Name", "Course", "Total Days", "Present",
                         "Absent", "Percentage (%)", "Status"])
        for s in summary:
            writer.writerow([s["roll_no"], s["name"], s["course"], s["total"],
                             s["present"], s["absent"], s["percentage"], s["status"]])
