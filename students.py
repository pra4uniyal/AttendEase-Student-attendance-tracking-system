"""
students.py
Student management logic: add, update, delete, view and search students.

All functions validate their input and raise ValueError with a
user-friendly message when something is wrong. Database problems raise
sqlite3.Error, which the GUI catches and displays.
"""

import re
import sqlite3

from db import get_cursor

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _validate(roll_no, name, course, year, email, phone):
    """Clean and validate form data. Returns a tuple ready for the database."""
    roll_no = (roll_no or "").strip().upper()
    name = (name or "").strip()
    course = (course or "").strip()
    email = (email or "").strip()
    phone = (phone or "").strip()

    if not roll_no:
        raise ValueError("Roll number is required.")
    if not name:
        raise ValueError("Student name is required.")
    if not course:
        raise ValueError("Course is required.")

    try:
        year = int(year)
    except (TypeError, ValueError):
        raise ValueError("Year must be a number between 1 and 4.")
    if not 1 <= year <= 4:
        raise ValueError("Year must be between 1 and 4.")

    if email and not EMAIL_PATTERN.match(email):
        raise ValueError("Please enter a valid email address.")
    if phone and not re.fullmatch(r"\d{7,15}", phone):
        raise ValueError("Phone number must contain 7 to 15 digits only.")

    return roll_no, name, course, year, email, phone


def add_student(roll_no, name, course, year, email="", phone=""):
    """Insert a new student and return the new student id."""
    data = _validate(roll_no, name, course, year, email, phone)
    try:
        with get_cursor(commit=True) as cur:
            cur.execute(
                "INSERT INTO students (roll_no, name, course, year, email, phone) "
                "VALUES (?,?,?,?,?,?)",
                data,
            )
            return cur.lastrowid
    except sqlite3.IntegrityError:
        raise ValueError(f"Roll number '{data[0]}' already exists.")


def update_student(student_id, roll_no, name, course, year, email="", phone=""):
    """Update an existing student's details."""
    data = _validate(roll_no, name, course, year, email, phone)
    try:
        with get_cursor(commit=True) as cur:
            cur.execute(
                "UPDATE students SET roll_no=?, name=?, course=?, year=?, email=?, phone=? "
                "WHERE id=?",
                data + (student_id,),
            )
            if cur.rowcount == 0:
                raise ValueError("Student not found. It may have been deleted.")
    except sqlite3.IntegrityError:
        raise ValueError(f"Roll number '{data[0]}' already belongs to another student.")


def delete_student(student_id):
    """Delete a student. Their attendance records are removed automatically (CASCADE)."""
    with get_cursor(commit=True) as cur:
        cur.execute("DELETE FROM students WHERE id=?", (student_id,))
        if cur.rowcount == 0:
            raise ValueError("Student not found. It may have been deleted already.")


def get_student(student_id):
    """Return one student as a sqlite3.Row, or None."""
    with get_cursor() as cur:
        cur.execute("SELECT * FROM students WHERE id=?", (student_id,))
        return cur.fetchone()


def get_all_students():
    """Return every student ordered by roll number."""
    with get_cursor() as cur:
        cur.execute("SELECT * FROM students ORDER BY roll_no")
        return cur.fetchall()


def search_students(keyword):
    """Find students whose name or roll number contains the keyword."""
    keyword = (keyword or "").strip()
    if not keyword:
        return get_all_students()
    like = f"%{keyword}%"
    with get_cursor() as cur:
        cur.execute(
            "SELECT * FROM students WHERE name LIKE ? OR roll_no LIKE ? ORDER BY roll_no",
            (like, like),
        )
        return cur.fetchall()


def count_students():
    """Total number of students."""
    with get_cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM students")
        return cur.fetchone()[0]
