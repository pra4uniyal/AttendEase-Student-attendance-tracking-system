# Student Attendance Tracking System

A Python mini-project for tracking daily student attendance, built with a
Tkinter GUI and an SQLite database. No external libraries are required.

## Features
- Admin login (passwords stored as salted PBKDF2 hashes, never plain text)
- Dashboard with total / present / absent students and today's attendance %
- Add, update, delete and view students (with input validation)
- Mark daily attendance (Present / Absent) for one, many or all students
- View attendance records filtered by date range, status, name or roll number
- Search students by name or roll number (live search)
- Attendance percentage per student, with "Low" flag below 75%
- Attendance reports with CSV export (opens in Excel)
- 12 sample students and ~3 weeks of sample attendance for testing

## Requirements
- Python 3.8+ (SQLite is built into Python)
- Tkinter (ships with standard Python on Windows/macOS;
  on Linux install it with `sudo apt install python3-tk`)

## Installation
1. Install Python from https://www.python.org (tick "Add Python to PATH" on Windows).
2. Put all project files in one folder (e.g. `attendance_tracker/`).
3. No `pip install` is needed.

## How to Run
```
cd attendance_tracker
python main.py
```
(use `python3 main.py` on Linux/macOS)

The database file `attendance.db` is created automatically on first run,
together with the tables and sample data.

**Default login:** username `admin`, password `admin123`

## Project Structure
```
attendance_tracker/
├── main.py         # Tkinter GUI - entry point (login, dashboard, all pages)
├── db.py           # SQLite connection, table creation, admin login, sample data
├── students.py     # Add / update / delete / view / search students
├── attendance.py   # Marking attendance, records, percentages, reports, CSV export
└── README.md
```

## Database Design
| Table        | Columns                                                      |
|--------------|--------------------------------------------------------------|
| `admins`     | id, username (unique), password_hash                         |
| `students`   | id, roll_no (unique), name, course, year, email, phone       |
| `attendance` | id, student_id (FK), date (YYYY-MM-DD), status (Present/Absent) |

Each student can have only one attendance entry per day. Deleting a student
also deletes their attendance records (`ON DELETE CASCADE`).

## How to Use
1. **Dashboard** - today's numbers, today's attendance list, and students with low attendance.
2. **Students** - fill the form and click *Add*. Click a row to load it into the form, then *Update* or *Delete*. Type in the search box to filter by name or roll number.
3. **Mark Attendance** - pick a date, select rows (Ctrl/Shift+click for many) and click *Mark Selected Present/Absent*. Double-click a row to toggle its status. *Mark All Listed Present* is a quick shortcut. Future dates are not allowed.
4. **Attendance Records** - filter past records by date range, status and search text.
5. **Reports** - choose a date range and click *Generate Report* for per-student totals and percentages, then *Export CSV* to save it.

## How the Percentage Is Calculated
- **Student percentage** = (days present / days with a recorded mark) x 100
- **Dashboard "Attendance Today"** = (students present today / total students) x 100
- A student below **75%** is shown as *Low* (change `MIN_PERCENTAGE` in `attendance.py`).

## Resetting the Sample Data
Close the app and delete `attendance.db`. A fresh database with the sample data is created on the next run.

## Possible Extensions
- Add a "late" / "leave" status
- Admin password change and multiple admin accounts
- Export reports to PDF
- Email alerts for students with low attendance
- Per-subject attendance and timetable support

## Note
Sample students are fictional and meant for demonstration only.
