"""
main.py
Student Attendance Tracking System
A college mini-project built with plain Python (Tkinter GUI, SQLite storage).

Run with:  python main.py
Default login:  admin / admin123
"""

import sqlite3
import tkinter as tk
from datetime import date, timedelta
from tkinter import ttk, messagebox, filedialog

import attendance
import students as student_service
from db import init_db, verify_admin

# ----------------------------------------------------------------------
# Theme (colors + fonts)
# ----------------------------------------------------------------------
BG = "#f1f5f9"          # page background
CARD = "#ffffff"        # white panels
SIDEBAR = "#1e293b"     # dark navy sidebar
SIDEBAR_HOVER = "#334155"
PRIMARY = "#2563eb"
PRIMARY_DARK = "#1d4ed8"
SUCCESS = "#16a34a"
DANGER = "#dc2626"
WARNING = "#d97706"
TEXT = "#0f172a"
MUTED = "#64748b"
BORDER = "#e2e8f0"

FONT = ("Segoe UI", 10)
FONT_BOLD = ("Segoe UI", 10, "bold")
FONT_TITLE = ("Segoe UI", 20, "bold")
FONT_SUB = ("Segoe UI", 12, "bold")

COURSES = ["B.Tech CSE", "B.Tech IT", "B.Tech ECE", "B.Tech ME", "BCA", "B.Sc CS", "BBA"]


def setup_styles(root):
    """Configure all ttk styles once so every screen looks consistent."""
    s = ttk.Style(root)
    try:
        s.theme_use("clam")   # 'clam' allows custom colors on every platform
    except tk.TclError:
        pass

    s.configure(".", font=FONT)
    s.configure("TFrame", background=BG)
    s.configure("Card.TFrame", background=CARD)
    s.configure("Sidebar.TFrame", background=SIDEBAR)
    s.configure("TLabel", background=BG, foreground=TEXT)
    s.configure("Card.TLabel", background=CARD, foreground=TEXT)
    s.configure("Muted.TLabel", background=BG, foreground=MUTED)
    s.configure("CardMuted.TLabel", background=CARD, foreground=MUTED)
    s.configure("Title.TLabel", background=BG, foreground=TEXT, font=FONT_TITLE)
    s.configure("Sub.TLabel", background=CARD, foreground=TEXT, font=FONT_SUB)
    s.configure("Brand.TLabel", background=SIDEBAR, foreground="white", font=("Segoe UI", 15, "bold"))
    s.configure("BrandSub.TLabel", background=SIDEBAR, foreground="#94a3b8", font=("Segoe UI", 9))
    s.configure("TEntry", padding=6, fieldbackground="white")
    s.configure("TCombobox", padding=5, fieldbackground="white")
    s.configure("TCheckbutton", background=CARD, foreground=MUTED)

    # Colored buttons: name -> (normal color, hover color, text color)
    buttons = {
        "Primary": (PRIMARY, PRIMARY_DARK, "white"),
        "Success": (SUCCESS, "#15803d", "white"),
        "Danger": (DANGER, "#b91c1c", "white"),
        "Secondary": ("#e2e8f0", "#cbd5e1", TEXT),
    }
    for name, (bg, hover, fg) in buttons.items():
        s.configure(f"{name}.TButton", background=bg, foreground=fg, font=FONT_BOLD,
                    padding=(12, 7), borderwidth=0, focusthickness=0, focuscolor=bg)
        s.map(f"{name}.TButton", background=[("active", hover), ("pressed", hover)])

    # Sidebar navigation buttons
    s.configure("Nav.TButton", background=SIDEBAR, foreground="#cbd5e1", anchor="w",
                padding=(20, 12), borderwidth=0, font=FONT_BOLD, focusthickness=0)
    s.map("Nav.TButton", background=[("active", SIDEBAR_HOVER)], foreground=[("active", "white")])
    s.configure("NavActive.TButton", background=PRIMARY, foreground="white", anchor="w",
                padding=(20, 12), borderwidth=0, font=FONT_BOLD, focusthickness=0)
    s.map("NavActive.TButton", background=[("active", PRIMARY)])

    # Tables
    s.configure("Treeview", background="white", fieldbackground="white", foreground=TEXT,
                rowheight=28, borderwidth=0, font=FONT)
    s.configure("Treeview.Heading", background="#e2e8f0", foreground=TEXT,
                font=FONT_BOLD, padding=6, relief="flat")
    s.map("Treeview", background=[("selected", PRIMARY)], foreground=[("selected", "white")])


# ----------------------------------------------------------------------
# Small reusable helpers
# ----------------------------------------------------------------------
def make_table(parent, columns, selectmode="browse"):
    """
    Build a Treeview with a vertical scrollbar.
    columns: list of (key, heading, width, anchor)
    Returns (container_frame, tree).
    """
    frame = ttk.Frame(parent, style="Card.TFrame")
    frame.rowconfigure(0, weight=1)
    frame.columnconfigure(0, weight=1)

    tree = ttk.Treeview(frame, columns=[c[0] for c in columns], show="headings",
                        selectmode=selectmode)
    for key, heading, width, anchor in columns:
        tree.heading(key, text=heading)
        tree.column(key, width=width, minwidth=40, anchor=anchor, stretch=True)

    vsb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=vsb.set)
    tree.grid(row=0, column=0, sticky="nsew")
    vsb.grid(row=0, column=1, sticky="ns")

    # Row styling: zebra stripes + colored status text
    tree.tag_configure("odd", background="#f8fafc")
    tree.tag_configure("even", background="white")
    tree.tag_configure("present", foreground=SUCCESS)
    tree.tag_configure("absent", foreground=DANGER)
    tree.tag_configure("low", foreground=DANGER)
    tree.tag_configure("good", foreground=SUCCESS)
    tree.tag_configure("unmarked", foreground=MUTED)
    return frame, tree


def fill_table(tree, rows, iids=None, status_col=None):
    """
    Replace the contents of a Treeview.
    rows: list of tuples; iids: optional list of row ids (e.g. student ids);
    status_col: index of a column holding Present/Absent/Low/Good text to color.
    """
    tree.delete(*tree.get_children())
    for i, row in enumerate(rows):
        tags = ["odd" if i % 2 else "even"]
        if status_col is not None:
            tags.append(str(row[status_col]).lower().replace(" ", ""))
        kwargs = {"iid": str(iids[i])} if iids else {}
        tree.insert("", "end", values=row, tags=tuple(tags), **kwargs)


def show_db_error(error):
    messagebox.showerror("Database Error", f"A database problem occurred:\n\n{error}")


# ----------------------------------------------------------------------
# Base class for every page in the dashboard
# ----------------------------------------------------------------------
class Page(ttk.Frame):
    title = ""

    def __init__(self, parent, app):
        super().__init__(parent, padding=22)
        self.app = app
        self.header = ttk.Frame(self)
        self.header.pack(fill="x", pady=(0, 14))
        ttk.Label(self.header, text=self.title, style="Title.TLabel").pack(side="left")
        self.body = ttk.Frame(self)
        self.body.pack(fill="both", expand=True)
        self.build()

    def build(self):
        """Create the widgets (overridden by each page)."""

    def refresh(self):
        """Reload data from the database (called every time the page is shown)."""

    def safe_date(self, text, allow_future=True):
        """Validate a date and show a warning if invalid. Returns None on failure."""
        try:
            return attendance.validate_date(text, allow_future)
        except ValueError as e:
            messagebox.showwarning("Invalid date", str(e))
            return None


# ----------------------------------------------------------------------
# Login screen
# ----------------------------------------------------------------------
class LoginFrame(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app

        card = ttk.Frame(self, style="Card.TFrame", padding=(40, 34))
        card.place(relx=0.5, rely=0.5, anchor="center")

        ttk.Label(card, text="🎓", style="Card.TLabel", font=("Segoe UI", 34)).pack()
        ttk.Label(card, text="Attendance Tracker", style="Card.TLabel",
                  font=("Segoe UI", 18, "bold")).pack(pady=(4, 0))
        ttk.Label(card, text="Admin sign in", style="CardMuted.TLabel").pack(pady=(0, 20))

        ttk.Label(card, text="Username", style="Card.TLabel").pack(anchor="w")
        self.user_var = tk.StringVar()
        self.user_entry = ttk.Entry(card, textvariable=self.user_var, width=32)
        self.user_entry.pack(pady=(2, 12))

        ttk.Label(card, text="Password", style="Card.TLabel").pack(anchor="w")
        self.pass_var = tk.StringVar()
        self.pass_entry = ttk.Entry(card, textvariable=self.pass_var, show="•", width=32)
        self.pass_entry.pack(pady=(2, 6))

        self.show_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(card, text="Show password", variable=self.show_var,
                        command=self.toggle_password).pack(anchor="w", pady=(0, 14))

        ttk.Button(card, text="Login", style="Primary.TButton",
                   command=self.on_login).pack(fill="x")
        ttk.Label(card, text="Default login: admin / admin123",
                  style="CardMuted.TLabel", font=("Segoe UI", 9)).pack(pady=(14, 0))

        self.user_entry.focus_set()
        self.user_entry.bind("<Return>", lambda e: self.pass_entry.focus_set())
        self.pass_entry.bind("<Return>", lambda e: self.on_login())

    def toggle_password(self):
        self.pass_entry.configure(show="" if self.show_var.get() else "•")

    def on_login(self):
        username = self.user_var.get().strip()
        password = self.pass_var.get()
        if not username or not password:
            messagebox.showwarning("Login", "Please enter both username and password.")
            return
        try:
            ok = verify_admin(username, password)
        except sqlite3.Error as e:
            show_db_error(e)
            return
        if ok:
            self.app.show_main()
        else:
            messagebox.showerror("Login failed", "Incorrect username or password.")
            self.pass_var.set("")
            self.pass_entry.focus_set()


# ----------------------------------------------------------------------
# Dashboard page
# ----------------------------------------------------------------------
class DashboardPage(Page):
    title = "Dashboard"

    def build(self):
        self.date_label = ttk.Label(self.header, style="Muted.TLabel", font=FONT_BOLD)
        self.date_label.pack(side="right")

        b = self.body
        for c in range(4):
            b.columnconfigure(c, weight=1, uniform="cards")
        b.rowconfigure(1, weight=1)

        # --- statistic cards ---
        self.values = {}
        cards = [
            ("total", "Total Students", PRIMARY),
            ("present", "Present Today", SUCCESS),
            ("absent", "Absent Today", DANGER),
            ("percentage", "Attendance Today", WARNING),
        ]
        for i, (key, label, color) in enumerate(cards):
            card = ttk.Frame(b, style="Card.TFrame")
            card.grid(row=0, column=i, sticky="nsew", pady=(0, 14),
                      padx=(0 if i == 0 else 7, 0 if i == 3 else 7))
            tk.Frame(card, bg=color, height=4).pack(fill="x")
            var = tk.StringVar(value="0")
            self.values[key] = var
            tk.Label(card, textvariable=var, font=("Segoe UI", 26, "bold"),
                     fg=color, bg=CARD).pack(anchor="w", padx=16, pady=(12, 0))
            tk.Label(card, text=label, font=FONT, fg=MUTED,
                     bg=CARD).pack(anchor="w", padx=16, pady=(0, 14))

        # --- today's attendance table ---
        left = ttk.Frame(b, style="Card.TFrame", padding=14)
        left.grid(row=1, column=0, columnspan=2, sticky="nsew", padx=(0, 7))
        left.rowconfigure(1, weight=1)
        left.columnconfigure(0, weight=1)
        ttk.Label(left, text="Today's Attendance", style="Sub.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 8))
        frame, self.today_tree = make_table(left, [
            ("roll", "Roll No", 90, "center"),
            ("name", "Name", 160, "w"),
            ("status", "Status", 90, "center"),
        ])
        frame.grid(row=1, column=0, sticky="nsew")

        # --- low attendance table ---
        right = ttk.Frame(b, style="Card.TFrame", padding=14)
        right.grid(row=1, column=2, columnspan=2, sticky="nsew", padx=(7, 0))
        right.rowconfigure(1, weight=1)
        right.columnconfigure(0, weight=1)
        ttk.Label(right, text=f"Low Attendance (below {attendance.MIN_PERCENTAGE:.0f}%)",
                  style="Sub.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 8))
        frame, self.low_tree = make_table(right, [
            ("roll", "Roll No", 90, "center"),
            ("name", "Name", 150, "w"),
            ("days", "Present/Total", 90, "center"),
            ("pct", "%", 60, "center"),
        ])
        frame.grid(row=1, column=0, sticky="nsew")

    def refresh(self):
        today = date.today().isoformat()
        self.date_label.configure(text=date.today().strftime("%A, %d %B %Y"))
        try:
            stats = attendance.get_daily_stats(today)
            today_rows = attendance.get_attendance_for_date(today)
            low = attendance.get_low_attendance()
        except sqlite3.Error as e:
            show_db_error(e)
            return

        self.values["total"].set(stats["total"])
        self.values["present"].set(stats["present"])
        self.values["absent"].set(stats["absent"])
        self.values["percentage"].set(f"{stats['percentage']}%")

        fill_table(self.today_tree,
                   [(r["roll_no"], r["name"], r["status"] or "Not Marked") for r in today_rows],
                   status_col=2)
        fill_table(self.low_tree,
                   [(s["roll_no"], s["name"], f"{s['present']}/{s['total']}", f"{s['percentage']}%")
                    for s in low],
                   status_col=None)


# ----------------------------------------------------------------------
# Students page (add / update / delete / view / search)
# ----------------------------------------------------------------------
class StudentsPage(Page):
    title = "Students"

    def build(self):
        b = self.body
        b.columnconfigure(1, weight=1)
        b.rowconfigure(0, weight=1)
        self.selected_id = None

        # --- form on the left ---
        form = ttk.Frame(b, style="Card.TFrame", padding=16)
        form.grid(row=0, column=0, sticky="ns", padx=(0, 14))
        ttk.Label(form, text="Student Details", style="Sub.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 10))

        self.vars = {k: tk.StringVar() for k in ("roll_no", "name", "course", "year", "email", "phone")}
        fields = [("Roll Number *", "roll_no"), ("Full Name *", "name"), ("Course *", "course"),
                  ("Year *", "year"), ("Email", "email"), ("Phone", "phone")]
        row = 1
        for label, key in fields:
            ttk.Label(form, text=label, style="Card.TLabel").grid(row=row, column=0, sticky="w")
            if key == "course":
                widget = ttk.Combobox(form, textvariable=self.vars[key], values=COURSES, width=26)
            elif key == "year":
                widget = ttk.Combobox(form, textvariable=self.vars[key], values=["1", "2", "3", "4"],
                                      state="readonly", width=26)
            else:
                widget = ttk.Entry(form, textvariable=self.vars[key], width=28)
            widget.grid(row=row + 1, column=0, sticky="ew", pady=(2, 9))
            row += 2

        ttk.Button(form, text="➕  Add Student", style="Success.TButton",
                   command=self.on_add).grid(row=row, column=0, sticky="ew", pady=(6, 4))
        ttk.Button(form, text="✏️  Update Selected", style="Primary.TButton",
                   command=self.on_update).grid(row=row + 1, column=0, sticky="ew", pady=4)
        ttk.Button(form, text="🗑  Delete Selected", style="Danger.TButton",
                   command=self.on_delete).grid(row=row + 2, column=0, sticky="ew", pady=4)
        ttk.Button(form, text="Clear Form", style="Secondary.TButton",
                   command=self.clear_form).grid(row=row + 3, column=0, sticky="ew", pady=4)

        # --- search + table on the right ---
        right = ttk.Frame(b, style="Card.TFrame", padding=14)
        right.grid(row=0, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(1, weight=1)

        bar = ttk.Frame(right, style="Card.TFrame")
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        ttk.Label(bar, text="Search (name or roll no):", style="Card.TLabel").pack(side="left")
        self.search_var = tk.StringVar()
        ttk.Entry(bar, textvariable=self.search_var, width=26).pack(side="left", padx=8)
        ttk.Button(bar, text="Show All", style="Secondary.TButton",
                   command=lambda: self.search_var.set("")).pack(side="left")
        self.count_label = ttk.Label(bar, style="CardMuted.TLabel")
        self.count_label.pack(side="right")
        # Search live as the user types
        self.search_var.trace_add("write", lambda *a: self.refresh())

        frame, self.tree = make_table(right, [
            ("roll", "Roll No", 95, "center"),
            ("name", "Name", 150, "w"),
            ("course", "Course", 95, "center"),
            ("year", "Year", 45, "center"),
            ("email", "Email", 170, "w"),
            ("phone", "Phone", 100, "center"),
        ])
        frame.grid(row=1, column=0, sticky="nsew")
        self.tree.bind("<<TreeviewSelect>>", self.on_select)

    # ---- data ----
    def refresh(self):
        try:
            rows = student_service.search_students(self.search_var.get())
        except sqlite3.Error as e:
            show_db_error(e)
            return
        fill_table(self.tree,
                   [(r["roll_no"], r["name"], r["course"], r["year"], r["email"], r["phone"])
                    for r in rows],
                   iids=[r["id"] for r in rows])
        self.count_label.configure(text=f"{len(rows)} student(s)")
        # Re-select the previously selected student if still visible
        if self.selected_id is not None and self.tree.exists(str(self.selected_id)):
            self.tree.selection_set(str(self.selected_id))

    def form_data(self):
        return {k: v.get() for k, v in self.vars.items()}

    def clear_form(self):
        for v in self.vars.values():
            v.set("")
        self.selected_id = None
        self.tree.selection_remove(self.tree.selection())

    def on_select(self, event=None):
        selection = self.tree.selection()
        if not selection:
            return
        self.selected_id = int(selection[0])
        try:
            s = student_service.get_student(self.selected_id)
        except sqlite3.Error as e:
            show_db_error(e)
            return
        if s:
            for key in self.vars:
                self.vars[key].set(s[key] if s[key] is not None else "")

    # ---- actions ----
    def on_add(self):
        try:
            student_service.add_student(**self.form_data())
        except ValueError as e:
            messagebox.showwarning("Cannot add student", str(e))
            return
        except sqlite3.Error as e:
            show_db_error(e)
            return
        messagebox.showinfo("Success", "Student added successfully.")
        self.clear_form()
        self.refresh()

    def on_update(self):
        if self.selected_id is None:
            messagebox.showinfo("Update", "Select a student from the table first.")
            return
        try:
            student_service.update_student(self.selected_id, **self.form_data())
        except ValueError as e:
            messagebox.showwarning("Cannot update student", str(e))
            return
        except sqlite3.Error as e:
            show_db_error(e)
            return
        messagebox.showinfo("Success", "Student details updated.")
        self.refresh()

    def on_delete(self):
        if self.selected_id is None:
            messagebox.showinfo("Delete", "Select a student from the table first.")
            return
        name = self.vars["name"].get()
        if not messagebox.askyesno(
                "Confirm delete",
                f"Delete '{name}'?\n\nAll attendance records of this student will also be removed. "
                "This cannot be undone."):
            return
        try:
            student_service.delete_student(self.selected_id)
        except ValueError as e:
            messagebox.showwarning("Delete", str(e))
        except sqlite3.Error as e:
            show_db_error(e)
            return
        self.clear_form()
        self.refresh()


# ----------------------------------------------------------------------
# Mark attendance page
# ----------------------------------------------------------------------
class MarkAttendancePage(Page):
    title = "Mark Attendance"

    def build(self):
        b = self.body
        b.columnconfigure(0, weight=1)
        b.rowconfigure(1, weight=1)

        # --- controls: date navigation + search ---
        bar = ttk.Frame(b, style="Card.TFrame", padding=12)
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        ttk.Label(bar, text="Date:", style="Card.TLabel", font=FONT_BOLD).pack(side="left")
        ttk.Button(bar, text="◀", width=3, style="Secondary.TButton",
                   command=lambda: self.shift_day(-1)).pack(side="left", padx=(8, 2))
        self.date_var = tk.StringVar(value=date.today().isoformat())
        date_entry = ttk.Entry(bar, textvariable=self.date_var, width=12, justify="center")
        date_entry.pack(side="left")
        date_entry.bind("<Return>", lambda e: self.refresh())
        ttk.Button(bar, text="▶", width=3, style="Secondary.TButton",
                   command=lambda: self.shift_day(1)).pack(side="left", padx=(2, 6))
        ttk.Button(bar, text="Today", style="Secondary.TButton",
                   command=self.go_today).pack(side="left", padx=2)
        ttk.Button(bar, text="Load", style="Primary.TButton",
                   command=self.refresh).pack(side="left", padx=2)

        self.search_var = tk.StringVar()
        ttk.Entry(bar, textvariable=self.search_var, width=22).pack(side="right")
        ttk.Label(bar, text="Search:", style="Card.TLabel").pack(side="right", padx=(0, 6))
        self.search_var.trace_add("write", lambda *a: self.refresh(silent=True))

        # --- table ---
        panel = ttk.Frame(b, style="Card.TFrame", padding=12)
        panel.grid(row=1, column=0, sticky="nsew")
        panel.columnconfigure(0, weight=1)
        panel.rowconfigure(0, weight=1)
        frame, self.tree = make_table(panel, [
            ("roll", "Roll No", 100, "center"),
            ("name", "Name", 220, "w"),
            ("course", "Course", 120, "center"),
            ("status", "Status", 110, "center"),
        ], selectmode="extended")
        frame.grid(row=0, column=0, sticky="nsew")
        self.tree.bind("<Double-1>", self.on_double_click)

        # --- action buttons ---
        actions = ttk.Frame(panel, style="Card.TFrame")
        actions.grid(row=1, column=0, sticky="ew", pady=(12, 0))
        ttk.Button(actions, text="✔ Mark Selected Present", style="Success.TButton",
                   command=lambda: self.mark_selected(attendance.PRESENT)).pack(side="left")
        ttk.Button(actions, text="✘ Mark Selected Absent", style="Danger.TButton",
                   command=lambda: self.mark_selected(attendance.ABSENT)).pack(side="left", padx=8)
        ttk.Button(actions, text="Mark All Listed Present", style="Primary.TButton",
                   command=self.mark_all_present).pack(side="left")
        self.summary_label = ttk.Label(actions, style="CardMuted.TLabel")
        self.summary_label.pack(side="right")
        ttk.Label(panel, text="Tip: select one or more rows (Ctrl/Shift+click), or double-click a row to toggle Present/Absent.",
                  style="CardMuted.TLabel", font=("Segoe UI", 9)).grid(row=2, column=0, sticky="w", pady=(8, 0))

    # ---- date helpers ----
    def go_today(self):
        self.date_var.set(date.today().isoformat())
        self.refresh()

    def shift_day(self, delta):
        day = self.safe_date(self.date_var.get())
        if day is None:
            return
        new_day = date.fromisoformat(day) + timedelta(days=delta)
        self.date_var.set(new_day.isoformat())
        self.refresh()

    # ---- data ----
    def refresh(self, silent=False):
        # silent=True is used while typing in the search box (no pop-ups)
        try:
            day = attendance.validate_date(self.date_var.get())
        except ValueError as e:
            if not silent:
                messagebox.showwarning("Invalid date", str(e))
            return
        try:
            rows = attendance.get_attendance_for_date(day, self.search_var.get())
        except sqlite3.Error as e:
            show_db_error(e)
            return
        fill_table(self.tree,
                   [(r["roll_no"], r["name"], r["course"], r["status"] or "Not Marked") for r in rows],
                   iids=[r["id"] for r in rows], status_col=3)
        present = sum(1 for r in rows if r["status"] == attendance.PRESENT)
        absent = sum(1 for r in rows if r["status"] == attendance.ABSENT)
        self.summary_label.configure(
            text=f"Present: {present}   Absent: {absent}   Not marked: {len(rows) - present - absent}")

    # ---- actions ----
    def _mark(self, ids, status):
        day = self.safe_date(self.date_var.get(), allow_future=False)
        if day is None:
            return
        try:
            attendance.mark_attendance_bulk(ids, day, status)
        except ValueError as e:
            messagebox.showwarning("Mark attendance", str(e))
            return
        except sqlite3.Error as e:
            show_db_error(e)
            return
        self.refresh()

    def mark_selected(self, status):
        ids = [int(i) for i in self.tree.selection()]
        if not ids:
            messagebox.showinfo("Mark attendance", "Select one or more students first.")
            return
        self._mark(ids, status)

    def mark_all_present(self):
        ids = [int(i) for i in self.tree.get_children()]
        if not ids:
            messagebox.showinfo("Mark attendance", "There are no students in the list.")
            return
        if messagebox.askyesno("Confirm", f"Mark all {len(ids)} listed student(s) as Present?"):
            self._mark(ids, attendance.PRESENT)

    def on_double_click(self, event):
        row = self.tree.identify_row(event.y)
        if not row:
            return
        current = self.tree.set(row, "status")
        new_status = attendance.ABSENT if current == attendance.PRESENT else attendance.PRESENT
        self._mark([int(row)], new_status)


# ----------------------------------------------------------------------
# View attendance records page
# ----------------------------------------------------------------------
class RecordsPage(Page):
    title = "Attendance Records"

    def build(self):
        b = self.body
        b.columnconfigure(0, weight=1)
        b.rowconfigure(1, weight=1)

        bar = ttk.Frame(b, style="Card.TFrame", padding=12)
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        self.from_var = tk.StringVar(value=(date.today() - timedelta(days=30)).isoformat())
        self.to_var = tk.StringVar(value=date.today().isoformat())
        self.search_var = tk.StringVar()
        self.status_var = tk.StringVar(value="All")

        ttk.Label(bar, text="From:", style="Card.TLabel").pack(side="left")
        ttk.Entry(bar, textvariable=self.from_var, width=11, justify="center").pack(side="left", padx=(4, 10))
        ttk.Label(bar, text="To:", style="Card.TLabel").pack(side="left")
        ttk.Entry(bar, textvariable=self.to_var, width=11, justify="center").pack(side="left", padx=(4, 10))
        ttk.Label(bar, text="Status:", style="Card.TLabel").pack(side="left")
        ttk.Combobox(bar, textvariable=self.status_var, values=["All", "Present", "Absent"],
                     state="readonly", width=9).pack(side="left", padx=(4, 10))
        ttk.Label(bar, text="Search:", style="Card.TLabel").pack(side="left")
        entry = ttk.Entry(bar, textvariable=self.search_var, width=18)
        entry.pack(side="left", padx=(4, 10))
        entry.bind("<Return>", lambda e: self.refresh())
        ttk.Button(bar, text="Filter", style="Primary.TButton", command=self.refresh).pack(side="left")
        ttk.Button(bar, text="Reset", style="Secondary.TButton", command=self.reset).pack(side="left", padx=6)

        panel = ttk.Frame(b, style="Card.TFrame", padding=12)
        panel.grid(row=1, column=0, sticky="nsew")
        panel.columnconfigure(0, weight=1)
        panel.rowconfigure(0, weight=1)
        frame, self.tree = make_table(panel, [
            ("date", "Date", 110, "center"),
            ("roll", "Roll No", 100, "center"),
            ("name", "Name", 220, "w"),
            ("course", "Course", 120, "center"),
            ("status", "Status", 100, "center"),
        ])
        frame.grid(row=0, column=0, sticky="nsew")
        self.count_label = ttk.Label(panel, style="CardMuted.TLabel")
        self.count_label.grid(row=1, column=0, sticky="e", pady=(8, 0))

    def reset(self):
        self.from_var.set((date.today() - timedelta(days=30)).isoformat())
        self.to_var.set(date.today().isoformat())
        self.search_var.set("")
        self.status_var.set("All")
        self.refresh()

    def refresh(self):
        start = self.safe_date(self.from_var.get())
        end = self.safe_date(self.to_var.get())
        if start is None or end is None:
            return
        if start > end:
            messagebox.showwarning("Invalid range", "'From' date cannot be after 'To' date.")
            return
        status = "" if self.status_var.get() == "All" else self.status_var.get()
        try:
            rows = attendance.get_records(start, end, self.search_var.get(), status)
        except sqlite3.Error as e:
            show_db_error(e)
            return
        fill_table(self.tree,
                   [(r["date"], r["roll_no"], r["name"], r["course"], r["status"]) for r in rows],
                   status_col=4)
        self.count_label.configure(text=f"{len(rows)} record(s) found")


# ----------------------------------------------------------------------
# Reports page (percentage per student + CSV export)
# ----------------------------------------------------------------------
class ReportsPage(Page):
    title = "Attendance Reports"

    def build(self):
        b = self.body
        b.columnconfigure(0, weight=1)
        b.rowconfigure(2, weight=1)
        self.summary = []
        self.range = ("", "")

        bar = ttk.Frame(b, style="Card.TFrame", padding=12)
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        self.from_var = tk.StringVar(value=(date.today() - timedelta(days=30)).isoformat())
        self.to_var = tk.StringVar(value=date.today().isoformat())
        self.search_var = tk.StringVar()

        ttk.Label(bar, text="From:", style="Card.TLabel").pack(side="left")
        ttk.Entry(bar, textvariable=self.from_var, width=11, justify="center").pack(side="left", padx=(4, 10))
        ttk.Label(bar, text="To:", style="Card.TLabel").pack(side="left")
        ttk.Entry(bar, textvariable=self.to_var, width=11, justify="center").pack(side="left", padx=(4, 10))
        ttk.Label(bar, text="Student:", style="Card.TLabel").pack(side="left")
        entry = ttk.Entry(bar, textvariable=self.search_var, width=18)
        entry.pack(side="left", padx=(4, 10))
        entry.bind("<Return>", lambda e: self.refresh())
        ttk.Button(bar, text="Generate Report", style="Primary.TButton",
                   command=self.refresh).pack(side="left")
        ttk.Button(bar, text="Export CSV", style="Success.TButton",
                   command=self.export_csv).pack(side="right")

        # Summary strip
        self.info_label = ttk.Label(b, style="Muted.TLabel", font=FONT_BOLD)
        self.info_label.grid(row=1, column=0, sticky="w", pady=(0, 8))

        panel = ttk.Frame(b, style="Card.TFrame", padding=12)
        panel.grid(row=2, column=0, sticky="nsew")
        panel.columnconfigure(0, weight=1)
        panel.rowconfigure(0, weight=1)
        frame, self.tree = make_table(panel, [
            ("roll", "Roll No", 100, "center"),
            ("name", "Name", 190, "w"),
            ("course", "Course", 110, "center"),
            ("total", "Total Days", 80, "center"),
            ("present", "Present", 70, "center"),
            ("absent", "Absent", 70, "center"),
            ("pct", "Attendance %", 100, "center"),
            ("status", "Status", 80, "center"),
        ])
        frame.grid(row=0, column=0, sticky="nsew")
        ttk.Label(panel, text=f"Students below {attendance.MIN_PERCENTAGE:.0f}% are marked 'Low'.",
                  style="CardMuted.TLabel", font=("Segoe UI", 9)).grid(row=1, column=0, sticky="w", pady=(8, 0))

    def refresh(self):
        start = self.safe_date(self.from_var.get())
        end = self.safe_date(self.to_var.get())
        if start is None or end is None:
            return
        if start > end:
            messagebox.showwarning("Invalid range", "'From' date cannot be after 'To' date.")
            return
        try:
            self.summary = attendance.get_student_summary(start, end, self.search_var.get())
            days = attendance.count_class_days(start, end)
        except sqlite3.Error as e:
            show_db_error(e)
            return
        self.range = (start, end)

        fill_table(self.tree,
                   [(s["roll_no"], s["name"], s["course"], s["total"], s["present"],
                     s["absent"], f"{s['percentage']}%", s["status"]) for s in self.summary],
                   status_col=7)

        total_marks = sum(s["total"] for s in self.summary)
        total_present = sum(s["present"] for s in self.summary)
        low = sum(1 for s in self.summary if s["status"] == "Low")
        self.info_label.configure(
            text=f"Class days: {days}     Average attendance: "
                 f"{attendance.calc_percentage(total_present, total_marks)}%     "
                 f"Students below {attendance.MIN_PERCENTAGE:.0f}%: {low}")

    def export_csv(self):
        if not self.summary:
            self.refresh()
        if not self.summary:
            messagebox.showinfo("Export", "There is no data to export.")
            return
        path = filedialog.asksaveasfilename(
            title="Save attendance report", defaultextension=".csv",
            initialfile=f"attendance_report_{date.today().isoformat()}.csv",
            filetypes=[("CSV files", "*.csv")])
        if not path:
            return
        try:
            attendance.export_report_csv(path, self.summary, *self.range)
        except OSError as e:
            messagebox.showerror("Export failed", f"Could not write the file:\n\n{e}")
            return
        messagebox.showinfo("Export", f"Report saved to:\n{path}")


# ----------------------------------------------------------------------
# Main application window
# ----------------------------------------------------------------------
class AttendanceApp(tk.Tk):
    NAV_ITEMS = [
        ("📊  Dashboard", DashboardPage),
        ("👥  Students", StudentsPage),
        ("✅  Mark Attendance", MarkAttendancePage),
        ("📋  Attendance Records", RecordsPage),
        ("📈  Reports", ReportsPage),
    ]

    def __init__(self):
        super().__init__()
        self.title("Student Attendance Tracking System")
        self.geometry("1180x700")
        self.minsize(1000, 620)
        self.configure(bg=BG)
        setup_styles(self)

        try:
            init_db()
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", f"Could not initialise the database:\n\n{e}")
            self.destroy()
            raise SystemExit(1)

        self.container = None
        self.show_login()

    # ---- screen switching ----
    def _clear(self):
        if self.container is not None:
            self.container.destroy()
        self.container = ttk.Frame(self)
        self.container.pack(fill="both", expand=True)

    def show_login(self):
        self._clear()
        LoginFrame(self.container, self).pack(fill="both", expand=True)

    def show_main(self):
        self._clear()
        self.container.columnconfigure(1, weight=1)
        self.container.rowconfigure(0, weight=1)

        # Sidebar
        sidebar = ttk.Frame(self.container, style="Sidebar.TFrame", width=230)
        sidebar.grid(row=0, column=0, sticky="ns")
        sidebar.grid_propagate(False)
        ttk.Label(sidebar, text="🎓 AttendTrack", style="Brand.TLabel").pack(anchor="w", padx=20, pady=(24, 0))
        ttk.Label(sidebar, text="Student Attendance System", style="BrandSub.TLabel").pack(
            anchor="w", padx=22, pady=(0, 24))

        self.nav_buttons = {}
        self.pages = {}
        content = ttk.Frame(self.container)
        content.grid(row=0, column=1, sticky="nsew")
        content.columnconfigure(0, weight=1)
        content.rowconfigure(0, weight=1)

        for label, page_class in self.NAV_ITEMS:
            btn = ttk.Button(sidebar, text=label, style="Nav.TButton",
                             command=lambda n=label: self.navigate(n))
            btn.pack(fill="x")
            self.nav_buttons[label] = btn
            page = page_class(content, self)
            page.grid(row=0, column=0, sticky="nsew")
            self.pages[label] = page

        ttk.Button(sidebar, text="🚪  Logout", style="Nav.TButton",
                   command=self.logout).pack(side="bottom", fill="x", pady=(0, 16))

        self.navigate(self.NAV_ITEMS[0][0])

    def navigate(self, label):
        """Show one page (raise it above the others) and reload its data."""
        for name, btn in self.nav_buttons.items():
            btn.configure(style="NavActive.TButton" if name == label else "Nav.TButton")
        page = self.pages[label]
        page.tkraise()
        page.refresh()

    def logout(self):
        if messagebox.askyesno("Logout", "Do you want to log out?"):
            self.show_login()


if __name__ == "__main__":
    app = AttendanceApp()
    app.mainloop()
