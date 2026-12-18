"""
School Management System  (reviewed + extended version)
-------------------------------------------------------
GUI application built with Python + CustomTkinter.

Modules (tabs):  Students | Teachers | Staff | Courses | Enrollment | Timetable |
                 Attendance | Results | Dashboard      (login required)

Widgets used : Entry, ComboBox, Buttons, Treeview, Frames + Grid layout
Database     : local SQLite file (school_system.db) so records persist.

Validation   : required fields, duplicate prevention, success messages,
               delete confirmation (single / multiple / all),
               "no record found" message for searches.

Added in this version
---------------------
* Attendance module  (student, date, status, remark) - one record per student/day
* Results module     (student, course, term, score, auto grade)
* Dashboard tab      (counts, attendance rate, average score, top students)
* Export current table to CSV
* Click a column heading to sort (ascending / descending)
* Optional fields (remark) + date validation
* Friendly handling of SQLite IntegrityError (no crash on constraint clash)
* Cascade cleanup: deleting a student/course removes their attendance/results
* Clearer message when the user tries to change a primary key

Added in revision 3
-------------------
* Login screen (first run creates the admin account; passwords are salted + hashed)
* Change-password dialog
* Enrollment module  (which student takes which course; same class only)
* Timetable module   (course, day, period, room; blocks teacher / class / room clashes)

Added in revision 2
-------------------
* Staff module        (principal, secretary, librarian, guard ... = other employees)
* Fix: renaming a student/course now updates their attendance/results rows
  (before, the old name stayed behind and the record could no longer be edited)
* Fix: Results grade always matches the score (it can no longer be set by hand)
* Fix: Dashboard layout row weight, and unsafe LIKE join on IDs containing "_"
* Result must be for a course of the student's own class
* Attendance cannot be recorded for a future date
* Database backup button and per-student report card export (CSV)

Run          : python school_management_system.py
Install      : pip install customtkinter
"""
import csv
import hashlib
import hmac
import os
import re
import sqlite3
from datetime import datetime
from pathlib import Path
import customtkinter as ctk
from tkinter import ttk, messagebox, filedialog

ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")

# The database is kept next to this script, wherever it is run from.
DB_PATH = Path(__file__).with_name("school_system.db")

# ----------------------------------------------------------------- colours
PRIMARY = "#1f4e79"
PRIMARY_HOVER = "#2a6099"
GREEN, GREEN_HOVER = "#2e8b57", "#226b43"
RED, RED_HOVER = "#c0392b", "#992d22"
GRAY, GRAY_HOVER = "gray50", "gray35"

# ---------------------------------------------------------- dropdown data
GRADES = [f"Grade {i}" for i in range(1, 13)]
GENDERS = ["Male", "Female"]
SUBJECTS = ["Mathematics", "English", "Amharic", "Physics", "Chemistry",
            "Biology", "History", "Geography", "Civics", "Computer Science",
            "Physical Education", "Art"]
QUALIFICATIONS = ["Diploma", "Bachelor's Degree", "Master's Degree", "PhD"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
PERIODS = [f"Period {i}" for i in range(1, 9)]
STAFF_ROLES = ["Principal", "Vice Principal", "Secretary", "Accountant",
               "Librarian", "Lab Technician", "Counselor", "Nurse",
               "IT Support", "Driver", "Security Guard", "Cleaner", "Other"]
ATTENDANCE_STATUS = ["Present", "Absent", "Late"]
TERMS = ["Term 1", "Term 2"]
LETTER_GRADES = ["A", "B", "C", "D", "F"]

ESC = " ESCAPE '\\'"          # used with LIKE so % and _ are treated literally


def like_escape(text):
    """Escape the special characters of an SQL LIKE pattern."""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def field(key, label, kind="entry", check="text", hint="", values=None,
          width=100, lo=None, hi=None, search=True, empty_msg=None,
          required=True):
    """Describe one form field / table column.

    kind  : "entry" (Entry widget) or "combo" (ComboBox widget)
    check : validation rule -> id, name, text, int, phone, email, choice, date
    """
    return dict(key=key, label=label, kind=kind, check=check, hint=hint,
                values=values, width=width, lo=lo, hi=hi, search=search,
                empty_msg=empty_msg, required=required)


def letter_grade(score):
    """Convert a numeric score (0-100) to a letter grade."""
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 60:
        return "D"
    return "F"


# ------------------------------------------------------------- passwords
def hash_password(password, salt=None):
    """Return (salt_hex, hash_hex) using PBKDF2-SHA256 (never store plain text)."""
    salt = salt or os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200_000)
    return salt.hex(), digest.hex()


def verify_password(password, salt_hex, hash_hex):
    _, digest = hash_password(password, bytes.fromhex(salt_hex))
    return hmac.compare_digest(digest, hash_hex)


def ensure_users_table(conn):
    conn.execute("CREATE TABLE IF NOT EXISTS users ("
                 "username TEXT PRIMARY KEY NOT NULL, "
                 "salt TEXT NOT NULL, pw_hash TEXT NOT NULL)")
    conn.commit()


# ---------------------------------------------------- cross-table helpers
def teacher_choices(conn):
    """Teachers shown in the Courses ComboBox, e.g. 'T001 - Abebe Kebede'."""
    rows = conn.execute("SELECT id, name FROM teachers ORDER BY id").fetchall()
    return [f"{i} - {n}" for i, n in rows]


def student_choices(conn):
    """Students shown in the Attendance / Results ComboBoxes."""
    rows = conn.execute("SELECT id, name FROM students ORDER BY id").fetchall()
    return [f"{i} - {n}" for i, n in rows]


def course_choices(conn):
    """Courses shown in the Results ComboBox, e.g. 'C001 - Mathematics (Grade 9)'."""
    rows = conn.execute(
        "SELECT id, name, class_name FROM courses ORDER BY id").fetchall()
    return [f"{i} - {n} ({c})" for i, n, c in rows]


def teacher_delete_guard(conn, teacher_id):
    """A teacher who is assigned to courses cannot be deleted."""
    n = conn.execute("SELECT COUNT(*) FROM courses WHERE teacher LIKE ?" + ESC,
                     (like_escape(teacher_id) + " - %",)).fetchone()[0]
    if n:
        return (f"Teacher '{teacher_id}' is assigned to {n} course(s).\n"
                "Reassign or delete those courses first.")
    return None


def teacher_after_update(conn, data):
    """Keep the Courses table in sync when a teacher's name changes."""
    conn.execute("UPDATE courses SET teacher=? WHERE teacher LIKE ?" + ESC,
                 (f"{data['id']} - {data['name']}",
                  like_escape(data["id"]) + " - %"))


def student_after_update(conn, data):
    """Keep Attendance / Results in sync when a student's name changes."""
    new = f"{data['id']} - {data['name']}"
    like = like_escape(data["id"]) + " - %"
    conn.execute("UPDATE attendance SET student=? WHERE student LIKE ?" + ESC, (new, like))
    for table in ("results", "enrollments"):
        conn.execute(f"UPDATE {table} SET student=? WHERE student LIKE ?" + ESC,
                     (new, like))


def course_after_update(conn, data):
    """Keep Results in sync when a course's name or class changes."""
    new = f"{data['id']} - {data['name']} ({data['class_name']})"
    for table in ("results", "enrollments", "timetable"):
        conn.execute(f"UPDATE {table} SET course=? WHERE course LIKE ?" + ESC,
                     (new, like_escape(data["id"]) + " - %"))


def attendance_row_check(conn, data):
    """Attendance cannot be recorded for a date in the future."""
    if data["date"] > datetime.now().strftime("%Y-%m-%d"):
        return "Attendance cannot be recorded for a future date."
    return None


def result_row_check(conn, data):
    """A result must be for a course given to the student's own class."""
    sid = data["student"].split(" - ", 1)[0]
    cid = data["course"].split(" - ", 1)[0]
    s = conn.execute("SELECT class_name FROM students WHERE id=?", (sid,)).fetchone()
    c = conn.execute("SELECT class_name FROM courses WHERE id=?", (cid,)).fetchone()
    if s and c and s[0] != c[0]:
        return (f"This student is in {s[0]}, but the course belongs to {c[0]}.\n"
                "Choose a course from the student's own class.")
    return None


def timetable_row_check(conn, data):
    """A teacher, a class or a room cannot be in two places at the same time."""
    cid = data["course"].split(" - ", 1)[0]
    course = conn.execute("SELECT class_name, teacher FROM courses WHERE id=?",
                          (cid,)).fetchone()
    if not course:
        return None
    base = ("SELECT 1 FROM timetable t JOIN courses c "
            "ON substr(t.course, 1, length(c.id) + 3) = c.id || ' - ' "
            "WHERE t.day=? AND t.period=? AND t.id<>? AND ")
    args = (data["day"], data["period"], data["id"])
    if conn.execute(base + "c.teacher=?", args + (course[1],)).fetchone():
        return f"Teacher '{course[1]}' already teaches another course in that period."
    if conn.execute(base + "c.class_name=?", args + (course[0],)).fetchone():
        return f"{course[0]} already has a lesson in that period."
    return None


def student_after_delete(conn, student_id):
    """Remove a student's attendance and results when the student is deleted."""
    conn.execute("DELETE FROM attendance WHERE student LIKE ?" + ESC,
                 (like_escape(student_id) + " - %",))
    conn.execute("DELETE FROM results WHERE student LIKE ?" + ESC,
                 (like_escape(student_id) + " - %",))
    conn.execute("DELETE FROM enrollments WHERE student LIKE ?" + ESC,
                 (like_escape(student_id) + " - %",))


def course_after_delete(conn, course_id):
    """Remove a course's results, enrollments and timetable slots with it."""
    for table in ("results", "enrollments", "timetable"):
        conn.execute(f"DELETE FROM {table} WHERE course LIKE ?" + ESC,
                     (like_escape(course_id) + " - %",))


# ------------------------------------------------------- module settings
MODULES = [
    dict(
        tab="Students", table="students", noun="student",
        title="Student Details",
        fields=[
            field("id", "Student ID", check="id", hint="e.g. S001", width=80),
            field("name", "Full Name", check="name", hint="Full name", width=170),
            field("gender", "Gender", "combo", "choice", values=GENDERS,
                  width=70, search=False),
            field("age", "Age", check="int", hint="e.g. 15", lo=3, hi=100, width=50),
            field("class_name", "Class", "combo", "choice", values=GRADES, width=85),
            field("phone", "Phone", check="phone", hint="Digits only", width=105),
            field("email", "Email", check="email", hint="name@example.com", width=200),
        ],
        unique=[("id",), ("email",)],
        on_update=student_after_update,
        on_delete=student_after_delete,
    ),
    dict(
        tab="Teachers", table="teachers", noun="teacher",
        title="Teacher Details",
        fields=[
            field("id", "Teacher ID", check="id", hint="e.g. T001", width=80),
            field("name", "Full Name", check="name", hint="Full name", width=170),
            field("gender", "Gender", "combo", "choice", values=GENDERS,
                  width=70, search=False),
            field("subject", "Subject", "combo", "choice", values=SUBJECTS, width=130),
            field("qualification", "Qualification", "combo", "choice",
                  values=QUALIFICATIONS, width=130, search=False),
            field("phone", "Phone", check="phone", hint="Digits only", width=105),
            field("email", "Email", check="email", hint="name@example.com", width=200),
        ],
        unique=[("id",), ("email",)],
        delete_guard=teacher_delete_guard,
        on_update=teacher_after_update,
    ),
    dict(
        tab="Staff", table="staff", noun="staff member",
        title="Staff Details",
        fields=[
            field("id", "Staff ID", check="id", hint="e.g. E001", width=80),
            field("name", "Full Name", check="name", hint="Full name", width=170),
            field("gender", "Gender", "combo", "choice", values=GENDERS,
                  width=70, search=False),
            field("role", "Role", "combo", "choice", values=STAFF_ROLES, width=130),
            field("hire_date", "Hire Date", check="date", hint="YYYY-MM-DD",
                  width=100, search=False),
            field("phone", "Phone", check="phone", hint="Digits only", width=105),
            field("email", "Email", check="email", hint="name@example.com", width=200),
        ],
        unique=[("id",), ("email",)],
    ),
    dict(
        tab="Courses", table="courses", noun="course",
        title="Course Details",
        fields=[
            field("id", "Course ID", check="id", hint="e.g. C001", width=80),
            field("name", "Course Name", check="text", hint="e.g. Mathematics",
                  width=180),
            field("class_name", "Class", "combo", "choice", values=GRADES, width=90),
            field("teacher", "Teacher", "combo", "choice", values=teacher_choices,
                  width=220,
                  empty_msg="No teachers are registered yet.\n"
                            "Please add a teacher in the Teachers tab first."),
            field("periods", "Periods / Week", check="int", hint="1 - 10",
                  lo=1, hi=10, width=110),
        ],
        # the same course name cannot be registered twice for the same class
        unique=[("id",), ("name", "class_name")],
        on_update=course_after_update,
        on_delete=course_after_delete,
    ),
    dict(
        tab="Enrollment", table="enrollments", noun="enrollment",
        title="Enrollment Details",
        fields=[
            field("id", "Enrollment ID", check="id", hint="e.g. N001", width=100),
            field("student", "Student", "combo", "choice", values=student_choices,
                  width=220,
                  empty_msg="No students are registered yet.\n"
                            "Please add a student in the Students tab first."),
            field("course", "Course", "combo", "choice", values=course_choices,
                  width=240,
                  empty_msg="No courses are registered yet.\n"
                            "Please add a course in the Courses tab first."),
        ],
        # a student can join a course only once
        unique=[("id",), ("student", "course")],
        row_check=result_row_check,          # same class only
    ),
    dict(
        tab="Timetable", table="timetable", noun="timetable slot",
        title="Timetable Details",
        fields=[
            field("id", "Slot ID", check="id", hint="e.g. TT001", width=80),
            field("course", "Course", "combo", "choice", values=course_choices,
                  width=240,
                  empty_msg="No courses are registered yet.\n"
                            "Please add a course in the Courses tab first."),
            field("day", "Day", "combo", "choice", values=DAYS, width=100,
                  search=False),
            field("period", "Period", "combo", "choice", values=PERIODS, width=90,
                  search=False),
            field("room", "Room", check="text", hint="e.g. Room 12", width=100),
        ],
        # two lessons cannot use the same room at the same time
        unique=[("id",), ("day", "period", "room")],
        row_check=timetable_row_check,
    ),
    dict(
        tab="Attendance", table="attendance", noun="attendance record",
        title="Attendance Details",
        fields=[
            field("id", "Record ID", check="id", hint="e.g. A001", width=80),
            field("student", "Student", "combo", "choice", values=student_choices,
                  width=220,
                  empty_msg="No students are registered yet.\n"
                            "Please add a student in the Students tab first."),
            field("date", "Date", check="date", hint="YYYY-MM-DD", width=100),
            field("status", "Status", "combo", "choice", values=ATTENDANCE_STATUS,
                  width=90),
            field("remark", "Remark", check="text", hint="Optional", width=180,
                  required=False),
        ],
        # one attendance record per student per day
        unique=[("id",), ("student", "date")],
        row_check=attendance_row_check,
    ),
    dict(
        tab="Results", table="results", noun="result",
        title="Result Details",
        fields=[
            field("id", "Result ID", check="id", hint="e.g. R001", width=80),
            field("student", "Student", "combo", "choice", values=student_choices,
                  width=220,
                  empty_msg="No students are registered yet.\n"
                            "Please add a student in the Students tab first."),
            field("course", "Course", "combo", "choice", values=course_choices,
                  width=240,
                  empty_msg="No courses are registered yet.\n"
                            "Please add a course in the Courses tab first."),
            field("term", "Term", "combo", "choice", values=TERMS, width=80),
            field("score", "Score", check="int", hint="0 - 100", lo=0, hi=100,
                  width=60),
            field("grade", "Grade", "combo", "choice", values=LETTER_GRADES,
                  width=60, search=False),
        ],
        # one result per student per course per term
        unique=[("id",), ("student", "course", "term")],
        auto_grade=True,
        row_check=result_row_check,
    ),
]


# =====================================================================
#  One reusable panel = form (left) + search bar, table and footer (right)
# =====================================================================
class Panel(ctk.CTkFrame):
    def __init__(self, master, conn, cfg):
        super().__init__(master, fg_color="transparent")
        self.conn = conn
        self.cfg = cfg
        self.table = cfg["table"]
        self.noun = cfg["noun"]
        self.fields = cfg["fields"]
        self.keys = [f["key"] for f in self.fields]
        self.pk = self.keys[0]
        self.widgets = {}
        self.current_rows = []
        self.sort_key = None
        self.sort_desc = False

        self.create_table()

        # panel grid: column 0 = form, column 1 = table area
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.build_form()
        self.build_table()
        self.load_records()

    # ---------------------------------------------------------- database
    def create_table(self):
        cols = []
        for i, f in enumerate(self.fields):
            sql_type = "INTEGER" if f["check"] == "int" else "TEXT"
            extra = "PRIMARY KEY NOT NULL" if i == 0 else "NOT NULL"
            cols.append(f'"{f["key"]}" {sql_type} {extra}')
        for group in self.cfg["unique"]:
            if group != (self.pk,):
                cols.append("UNIQUE (" + ", ".join(f'"{k}"' for k in group) + ")")
        self.conn.execute(
            f'CREATE TABLE IF NOT EXISTS "{self.table}" ({", ".join(cols)})')
        self.conn.commit()

    def select_sql(self):
        return ("SELECT " + ", ".join(f'"{k}"' for k in self.keys) +
                f' FROM "{self.table}"')

    def count(self):
        return self.conn.execute(f'SELECT COUNT(*) FROM "{self.table}"').fetchone()[0]

    # ---------------------------------------------------------------- UI
    def build_form(self):
        form = ctk.CTkFrame(self, corner_radius=12)
        form.grid(row=0, column=0, sticky="ns", padx=(0, 8), pady=5)

        ctk.CTkLabel(form, text=self.cfg["title"], text_color=PRIMARY,
                     font=("Segoe UI", 18, "bold")
                     ).grid(row=0, column=0, columnspan=2, pady=(15, 10))

        for i, f in enumerate(self.fields, start=1):
            star = " *" if f["required"] else ""
            ctk.CTkLabel(form, text=f["label"] + star, anchor="w", width=105
                         ).grid(row=i, column=0, padx=(15, 5), pady=7, sticky="w")
            if f["kind"] == "combo":
                w = ctk.CTkComboBox(form, width=210, values=self.choices(f),
                                    state="readonly")
                w.set("")
            else:
                w = ctk.CTkEntry(form, width=210, placeholder_text=f["hint"])
            w.grid(row=i, column=1, padx=(5, 15), pady=7)
            self.widgets[f["key"]] = w

        # auto-fill the letter grade when the score changes
        if self.cfg.get("auto_grade"):
            self.widgets["score"].bind("<KeyRelease>", self._auto_grade)

        # buttons (2 x 2 grid inside their own frame)
        btns = ctk.CTkFrame(form, fg_color="transparent")
        btns.grid(row=len(self.fields) + 1, column=0, columnspan=2, pady=15)
        ctk.CTkButton(btns, text="Register", width=110, command=self.add_record
                      ).grid(row=0, column=0, padx=6, pady=6)
        ctk.CTkButton(btns, text="Update", width=110, fg_color=GREEN,
                      hover_color=GREEN_HOVER, command=self.update_record
                      ).grid(row=0, column=1, padx=6, pady=6)
        ctk.CTkButton(btns, text="Delete", width=110, fg_color=RED,
                      hover_color=RED_HOVER, command=self.delete_selected
                      ).grid(row=1, column=0, padx=6, pady=6)
        ctk.CTkButton(btns, text="Clear", width=110, fg_color=GRAY,
                      hover_color=GRAY_HOVER, command=self.clear_form
                      ).grid(row=1, column=1, padx=6, pady=6)

    def _auto_grade(self, _event=None):
        """Fill the Grade combo from the Score entry (0-100)."""
        raw = self.widgets["score"].get().strip()
        if re.fullmatch(r"[0-9]+", raw) and 0 <= int(raw) <= 100:
            self.widgets["grade"].set(letter_grade(int(raw)))

    def build_table(self):
        right = ctk.CTkFrame(self, corner_radius=12)
        right.grid(row=0, column=1, sticky="nsew", padx=(8, 0), pady=5)
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(1, weight=1)

        # ---- search bar
        bar = ctk.CTkFrame(right, fg_color="transparent")
        bar.grid(row=0, column=0, columnspan=2, sticky="ew", padx=10, pady=10)
        bar.grid_columnconfigure(1, weight=1)
        self.search_fields = [f for f in self.fields if f["search"]]
        self.c_search = ctk.CTkComboBox(
            bar, width=140, state="readonly",
            values=["All"] + [f["label"] for f in self.search_fields])
        self.c_search.set("All")
        self.c_search.grid(row=0, column=0, padx=(0, 8))
        self.e_search = ctk.CTkEntry(
            bar, placeholder_text=f"Search {self.noun}s...")
        self.e_search.grid(row=0, column=1, sticky="ew", padx=(0, 8))
        self.e_search.bind("<Return>", lambda e: self.search())
        ctk.CTkButton(bar, text="Search", width=90, command=self.search
                      ).grid(row=0, column=2, padx=(0, 8))
        ctk.CTkButton(bar, text="Show All", width=90, fg_color=GRAY,
                      hover_color=GRAY_HOVER, command=self.show_all
                      ).grid(row=0, column=3)

        # ---- Treeview with both scrollbars
        self.tree = ttk.Treeview(right, columns=self.keys, show="headings",
                                 selectmode="extended")
        for f in self.fields:
            self.tree.heading(f["key"], text=f["label"],
                              command=lambda k=f["key"]: self.sort_by(k))
            self.tree.column(f["key"], width=f["width"], anchor="w")
        self.tree.tag_configure("even", background="white")
        self.tree.tag_configure("odd", background="#eef4fa")
        self.tree.grid(row=1, column=0, sticky="nsew", padx=(10, 0), pady=(0, 0))
        self.tree.bind("<<TreeviewSelect>>", self.on_select)

        vsb = ctk.CTkScrollbar(right, command=self.tree.yview)
        vsb.grid(row=1, column=1, sticky="ns", padx=(0, 10))
        hsb = ctk.CTkScrollbar(right, orientation="horizontal",
                               command=self.tree.xview)
        hsb.grid(row=2, column=0, sticky="ew", padx=(10, 0), pady=(2, 5))
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        # ---- footer
        foot = ctk.CTkFrame(right, fg_color="transparent")
        foot.grid(row=3, column=0, columnspan=2, sticky="ew", padx=10, pady=(0, 10))
        foot.grid_columnconfigure(0, weight=1)
        self.lbl_count = ctk.CTkLabel(foot, text="", font=("Segoe UI", 12, "bold"))
        self.lbl_count.grid(row=0, column=0, sticky="w")
        ctk.CTkButton(foot, text="Export CSV", width=110, fg_color=GRAY,
                      hover_color=GRAY_HOVER, command=self.export_csv
                      ).grid(row=0, column=1, padx=(0, 8))
        ctk.CTkButton(foot, text="Delete All Records", width=150, fg_color=RED,
                      hover_color=RED_HOVER, command=self.delete_all
                      ).grid(row=0, column=2)

    # ----------------------------------------------------------- helpers
    def choices(self, f):
        v = f["values"]
        return v(self.conn) if callable(v) else v

    def refresh_choices(self):
        """Reload ComboBox lists that depend on other tables (e.g. teachers)."""
        for f in self.fields:
            if callable(f["values"]):
                self.widgets[f["key"]].configure(values=self.choices(f))

    def label_of(self, key):
        return next(f["label"] for f in self.fields if f["key"] == key)

    def get_form(self):
        data = {}
        for f in self.fields:
            value = self.widgets[f["key"]].get().strip()
            if f["check"] == "email":
                value = value.lower()
            elif f["check"] == "id":
                value = value.upper()
            data[f["key"]] = value
        # the letter grade is always derived from the score, never typed by hand
        if self.cfg.get("auto_grade") and re.fullmatch(r"[0-9]+", data["score"]) \
                and 0 <= int(data["score"]) <= 100:
            data["grade"] = letter_grade(int(data["score"]))
        return data

    def row_values(self, data):
        return tuple(int(data[f["key"]]) if f["check"] == "int" else data[f["key"]]
                     for f in self.fields)

    def check_field(self, f, v):
        """Return an error message for one field, or None if it is valid."""
        label, rule = f["label"], f["check"]
        if rule == "id" and not re.fullmatch(r"[A-Za-z0-9_-]{1,20}", v):
            return f"{label} may contain only letters, digits, '-' or '_' (max 20, no spaces)."
        if rule == "name" and (len(v) < 2 or any(c.isdigit() for c in v)):
            return f"{label} must have at least 2 characters and no digits."
        if rule == "text" and len(v) < 2:
            return f"{label} must have at least 2 characters."
        if rule == "int":
            if not re.fullmatch(r"[0-9]+", v) or not (f["lo"] <= int(v) <= f["hi"]):
                return f"{label} must be a whole number between {f['lo']} and {f['hi']}."
        if rule == "phone" and not re.fullmatch(r"[0-9]{7,15}", v):
            return f"{label} must contain 7-15 digits only."
        if rule == "email" and not re.match(r"^[\w.+-]+@[\w-]+\.[\w.-]+$", v):
            return "Please enter a valid email address."
        if rule == "date":
            try:
                datetime.strptime(v, "%Y-%m-%d")
            except ValueError:
                return f"{label} must be a valid date in YYYY-MM-DD format."
        if rule == "choice" and v not in self.choices(f):
            return f"Please choose a valid {label} from the list."
        return None

    def validate(self, data):
        # a dependent list (e.g. teachers) that is still empty
        for f in self.fields:
            if f["empty_msg"] and not self.choices(f):
                messagebox.showwarning("Nothing to Select", f["empty_msg"])
                return False
        # prevent registration when required fields are empty
        missing = [f["label"] for f in self.fields
                   if f["required"] and not data[f["key"]]]
        if missing:
            messagebox.showwarning(
                "Missing Data",
                "Please fill in all required fields:\n" + ", ".join(missing))
            return False
        for f in self.fields:
            if not data[f["key"]]:          # optional field left empty
                continue
            error = self.check_field(f, data[f["key"]])
            if error:
                messagebox.showwarning(f"Invalid {f['label']}", error)
                return False
        row_check = self.cfg.get("row_check")        # rules that span fields
        if row_check:
            message = row_check(self.conn, data)
            if message:
                messagebox.showwarning("Invalid Data", message)
                return False
        return True

    def find_duplicate(self, data, exclude_pk=None):
        """Return a message if the record duplicates an existing one."""
        for group in self.cfg["unique"]:
            cond = " AND ".join(f'lower(CAST("{k}" AS TEXT)) = ?' for k in group)
            params = [data[k].lower() for k in group]
            if exclude_pk is not None:
                cond += f' AND "{self.pk}" <> ?'
                params.append(exclude_pk)
            if self.conn.execute(
                    f'SELECT 1 FROM "{self.table}" WHERE {cond}', params).fetchone():
                labels = " and ".join(self.label_of(k) for k in group)
                values = " / ".join(data[k] for k in group)
                return (f"A {self.noun} with {labels} '{values}' "
                        "already exists.")
        return None

    def clear_fields_only(self):
        for f in self.fields:
            w = self.widgets[f["key"]]
            if f["kind"] == "combo":
                w.set("")
            else:
                w.delete(0, "end")

    def clear_form(self):
        self.clear_fields_only()
        self.tree.selection_remove(self.tree.selection())

    def load_records(self, rows=None):
        total = self.count()
        filtered = rows is not None
        if rows is None:
            rows = self.conn.execute(
                self.select_sql() + f' ORDER BY "{self.pk}"').fetchall()
        self.current_rows = list(rows)
        self.tree.delete(*self.tree.get_children())
        for n, r in enumerate(self.current_rows):
            self.tree.insert("", "end", iid=r[0], values=r,
                             tags=("odd" if n % 2 else "even",))
        label = self.noun.capitalize() + "s"
        self.lbl_count.configure(
            text=f"Showing {len(self.current_rows)} of {total} {label.lower()}"
            if filtered else f"Total {label.lower()}: {total}")

    def sort_by(self, key):
        """Sort the currently displayed rows by a column (toggle asc/desc)."""
        if self.sort_key == key:
            self.sort_desc = not self.sort_desc
        else:
            self.sort_key, self.sort_desc = key, False
        idx = self.keys.index(key)
        f = next(x for x in self.fields if x["key"] == key)

        def sort_value(row):
            v = row[idx]
            if f["check"] == "int":
                return int(v)
            return str(v).lower()

        rows = sorted(self.current_rows, key=sort_value, reverse=self.sort_desc)
        self.load_records(rows)

    def export_csv(self):
        """Save the currently displayed rows to a CSV file."""
        if not self.current_rows:
            messagebox.showinfo("Export", "There is nothing to export.")
            return
        path = filedialog.asksaveasfilename(
            title="Export to CSV", defaultextension=".csv",
            initialfile=f"{self.table}.csv",
            filetypes=[("CSV files", "*.csv")])
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8") as fh:
                writer = csv.writer(fh)
                writer.writerow([f["label"] for f in self.fields])
                writer.writerows(self.current_rows)
        except OSError as exc:
            messagebox.showerror("Export Failed", str(exc))
            return
        messagebox.showinfo("Exported", f"Saved {len(self.current_rows)} row(s) to:\n{path}")

    def on_select(self, _event=None):
        sel = self.tree.selection()
        if len(sel) != 1:
            return
        # read from the database (not the Treeview) so values like
        # phone numbers keep their leading zeros
        row = self.conn.execute(
            self.select_sql() + f' WHERE "{self.pk}"=?', (sel[0],)).fetchone()
        if row is None:
            return
        self.clear_fields_only()
        for f, value in zip(self.fields, row):
            w = self.widgets[f["key"]]
            if f["kind"] == "combo":
                w.set(str(value))
            else:
                w.insert(0, str(value))

    # -------------------------------------------------------- operations
    def add_record(self):
        data = self.get_form()
        if not self.validate(data):
            return
        duplicate = self.find_duplicate(data)
        if duplicate:                                   # prevent duplicate data
            messagebox.showerror("Duplicate", duplicate)
            return
        marks = ", ".join("?" * len(self.keys))
        cols = ", ".join(f'"{k}"' for k in self.keys)
        try:
            self.conn.execute(
                f'INSERT INTO "{self.table}" ({cols}) VALUES ({marks})',
                self.row_values(data))
            self.conn.commit()
        except sqlite3.IntegrityError as exc:
            self.conn.rollback()
            messagebox.showerror("Database Error",
                                 f"Could not save the record:\n{exc}")
            return
        self.load_records()
        self.clear_form()
        messagebox.showinfo("Success",
                            f"{self.noun.capitalize()} registered successfully!")

    def update_record(self):
        data = self.get_form()
        if not self.validate(data):
            return
        pk_value = data[self.pk]
        sel = self.tree.selection()
        if len(sel) != 1:
            messagebox.showerror(
                "Cannot Update",
                f"Select the {self.noun} in the table first.")
            return
        if sel[0] != pk_value:
            messagebox.showerror(
                "Cannot Update",
                f"The {self.label_of(self.pk)} cannot be changed.\n"
                f"Restore it to '{sel[0]}' or clear the form and register a new record.")
            return
        duplicate = self.find_duplicate(data, exclude_pk=pk_value)
        if duplicate:
            messagebox.showerror("Duplicate", duplicate)
            return
        others = self.keys[1:]
        values = self.row_values(data)[1:]
        assignments = ", ".join(f'"{k}"=?' for k in others)
        try:
            self.conn.execute(
                f'UPDATE "{self.table}" SET {assignments} WHERE "{self.pk}"=?',
                values + (pk_value,))
            if self.cfg.get("on_update"):
                self.cfg["on_update"](self.conn, data)
            self.conn.commit()
        except sqlite3.IntegrityError as exc:
            self.conn.rollback()
            messagebox.showerror("Database Error",
                                 f"Could not update the record:\n{exc}")
            return
        self.load_records()
        self.clear_form()
        messagebox.showinfo("Success",
                            f"{self.noun.capitalize()} updated successfully!")

    def blocked_by_guard(self, pk_values):
        """True (after showing a message) if a record may not be deleted."""
        guard = self.cfg.get("delete_guard")
        if guard:
            for pk in pk_values:
                message = guard(self.conn, pk)
                if message:
                    messagebox.showerror("Cannot Delete", message)
                    return True
        return False

    def delete_selected(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("No Selection",
                                   "Select one or more records to delete.")
            return
        if self.blocked_by_guard(sel):
            return
        # ask for confirmation before deleting one or many records
        if not messagebox.askyesno("Confirm Delete",
                                   f"Delete {len(sel)} selected record(s)?"):
            return
        for pk in sel:                      # each row id is the primary key
            self.conn.execute(f'DELETE FROM "{self.table}" WHERE "{self.pk}"=?', (pk,))
            if self.cfg.get("on_delete"):
                self.cfg["on_delete"](self.conn, pk)
        self.conn.commit()
        self.load_records()
        self.clear_form()
        messagebox.showinfo("Deleted", "Selected record(s) deleted.")

    def delete_all(self):
        total = self.count()
        if total == 0:
            messagebox.showinfo("Empty", "There are no records to delete.")
            return
        all_ids = [r[0] for r in self.conn.execute(
            f'SELECT "{self.pk}" FROM "{self.table}"')]
        if self.blocked_by_guard(all_ids):
            return
        if not messagebox.askyesno(
                "Confirm Delete All",
                f"Delete ALL {total} records? This cannot be undone."):
            return
        self.conn.execute(f'DELETE FROM "{self.table}"')
        if self.cfg.get("on_delete"):
            for pk in all_ids:
                self.cfg["on_delete"](self.conn, pk)
        self.conn.commit()
        self.load_records()
        self.clear_form()
        messagebox.showinfo("Deleted", "All records deleted.")

    def search(self):
        term = self.e_search.get().strip()
        if not term:
            messagebox.showwarning("Search", "Type something to search for.")
            return
        choice = self.c_search.get()
        columns = [f["key"] for f in self.search_fields
                   if choice in ("All", f["label"])]
        where = " OR ".join(f'CAST("{k}" AS TEXT) LIKE ?{ESC}' for k in columns)
        like = f"%{like_escape(term)}%"
        rows = self.conn.execute(
            self.select_sql() + f' WHERE {where} ORDER BY "{self.pk}"',
            [like] * len(columns)).fetchall()
        if not rows:                         # message when nothing matches
            messagebox.showinfo("No Results",
                                f"No matching record found for '{term}'.")
            return
        self.load_records(rows)

    def show_all(self):
        self.e_search.delete(0, "end")
        self.c_search.set("All")
        self.load_records()


# =====================================================================
#  Dashboard tab
# =====================================================================
class Dashboard(ctk.CTkFrame):
    def __init__(self, master, conn):
        super().__init__(master, fg_color="transparent")
        self.conn = conn
        self.grid_columnconfigure((0, 1, 2, 3), weight=1)
        self.grid_rowconfigure(3, weight=1)

        ctk.CTkLabel(self, text="School Overview", text_color=PRIMARY,
                     font=("Segoe UI", 20, "bold")
                     ).grid(row=0, column=0, columnspan=4, sticky="w", padx=10, pady=(10, 5))

        self.cards = {}
        card_defs = [("students", "Students"), ("teachers", "Teachers"),
                     ("staff", "Other Staff"), ("courses", "Courses"),
                     ("attendance", "Attendance Records"),
                     ("rate", "Attendance Rate"), ("avg", "Average Score")]
        for i, (key, title) in enumerate(card_defs):
            card = ctk.CTkFrame(self, corner_radius=12)
            card.grid(row=1 + i // 4, column=i % 4, sticky="ew", padx=8, pady=8)
            ctk.CTkLabel(card, text=title, font=("Segoe UI", 12),
                         text_color="gray40").pack(anchor="w", padx=14, pady=(10, 0))
            val = ctk.CTkLabel(card, text="0", font=("Segoe UI", 26, "bold"),
                               text_color=PRIMARY)
            val.pack(anchor="w", padx=14, pady=(0, 10))
            self.cards[key] = val

        top = ctk.CTkFrame(self, corner_radius=12)
        top.grid(row=3, column=0, columnspan=4, sticky="nsew", padx=8, pady=8)
        ctk.CTkLabel(top, text="Top Students (by average score)", text_color=PRIMARY,
                     font=("Segoe UI", 14, "bold")).pack(anchor="w", padx=14, pady=(10, 4))
        self.top_tree = ttk.Treeview(top, columns=("id", "name", "avg", "records"),
                                     show="headings", height=6)
        for col, text, w in [("id", "Student ID", 100), ("name", "Full Name", 220),
                             ("avg", "Average Score", 130), ("records", "Results", 90)]:
            self.top_tree.heading(col, text=text)
            self.top_tree.column(col, width=w, anchor="w")
        self.top_tree.pack(fill="both", expand=True, padx=14, pady=(0, 8))

        # report card export
        rep_bar = ctk.CTkFrame(top, fg_color="transparent")
        rep_bar.pack(fill="x", padx=14, pady=(0, 12))
        ctk.CTkLabel(rep_bar, text="Report card:").pack(side="left")
        self.c_report = ctk.CTkComboBox(rep_bar, width=260, state="readonly", values=[])
        self.c_report.set("")
        self.c_report.pack(side="left", padx=8)
        ctk.CTkButton(rep_bar, text="Export Report Card (CSV)", width=190,
                      command=self.export_report).pack(side="left")
        self.refresh()

    def refresh(self):
        q = lambda sql: self.conn.execute(sql).fetchone()[0]
        self.cards["students"].configure(text=str(q("SELECT COUNT(*) FROM students")))
        self.cards["teachers"].configure(text=str(q("SELECT COUNT(*) FROM teachers")))
        self.cards["staff"].configure(text=str(q("SELECT COUNT(*) FROM staff")))
        self.cards["courses"].configure(text=str(q("SELECT COUNT(*) FROM courses")))
        total_att = q("SELECT COUNT(*) FROM attendance")
        self.cards["attendance"].configure(text=str(total_att))
        if total_att:
            present = q("SELECT COUNT(*) FROM attendance WHERE status IN ('Present','Late')")
            rate = f"{present / total_att * 100:.1f}%"
        else:
            rate = "—"
        self.cards["rate"].configure(text=rate)
        avg = self.conn.execute("SELECT AVG(score) FROM results").fetchone()[0]
        self.cards["avg"].configure(text=f"{avg:.1f}" if avg is not None else "—")

        self.top_tree.delete(*self.top_tree.get_children())
        rows = self.conn.execute(
            "SELECT s.id, s.name, ROUND(AVG(r.score), 1), COUNT(*) "
            "FROM results r JOIN students s "
            "ON substr(r.student, 1, length(s.id) + 3) = s.id || ' - ' "
            "GROUP BY s.id, s.name ORDER BY AVG(r.score) DESC LIMIT 5").fetchall()
        for r in rows:
            self.top_tree.insert("", "end", values=r)
        self.c_report.configure(values=student_choices(self.conn))

    def export_report(self):
        """Write one student's details, results and attendance summary to CSV."""
        choice = self.c_report.get()
        if not choice:
            messagebox.showwarning("Report Card", "Choose a student first.")
            return
        sid = choice.split(" - ", 1)[0]
        st = self.conn.execute(
            "SELECT id, name, gender, age, class_name FROM students WHERE id=?",
            (sid,)).fetchone()
        if st is None:
            messagebox.showerror("Report Card", "Student not found.")
            return
        results = self.conn.execute(
            "SELECT course, term, score, grade FROM results "
            "WHERE substr(student, 1, ?) = ? ORDER BY term, course",
            (len(sid) + 3, sid + " - ")).fetchall()
        att = dict(self.conn.execute(
            "SELECT status, COUNT(*) FROM attendance "
            "WHERE substr(student, 1, ?) = ? GROUP BY status",
            (len(sid) + 3, sid + " - ")).fetchall())
        path = filedialog.asksaveasfilename(
            title="Save report card", defaultextension=".csv",
            initialfile=f"report_{sid}.csv", filetypes=[("CSV files", "*.csv")])
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh)
                w.writerow(["Student ID", "Name", "Gender", "Age", "Class"])
                w.writerow(st)
                w.writerow([])
                w.writerow(["Course", "Term", "Score", "Grade"])
                w.writerows(results)
                if results:
                    avg = sum(r[2] for r in results) / len(results)
                    w.writerow(["Average", "", f"{avg:.1f}", letter_grade(avg)])
                w.writerow([])
                w.writerow(["Present", "Late", "Absent"])
                w.writerow([att.get("Present", 0), att.get("Late", 0),
                            att.get("Absent", 0)])
        except OSError as exc:
            messagebox.showerror("Export Failed", str(exc))
            return
        messagebox.showinfo("Report Card", f"Saved to:\n{path}")


# =====================================================================
#  Login / first-run setup
# =====================================================================
class LoginWindow(ctk.CTk):
    MAX_ATTEMPTS = 5

    def __init__(self, conn, first_run):
        super().__init__()
        self.conn, self.first_run = conn, first_run
        self.ok, self.username, self.attempts = False, "", 0
        self.title("School Management System - " + ("Setup" if first_run else "Login"))
        self.geometry("380x430" if first_run else "380x340")
        self.resizable(False, False)

        ctk.CTkLabel(self, text="\U0001F393  School Management System",
                     font=("Segoe UI", 18, "bold"), text_color=PRIMARY
                     ).pack(pady=(25, 4))
        ctk.CTkLabel(self, text=("Create the administrator account" if first_run
                                 else "Please sign in to continue"),
                     text_color="gray40").pack(pady=(0, 15))
        self.e_user = ctk.CTkEntry(self, width=260, placeholder_text="Username")
        self.e_user.pack(pady=6)
        self.e_pass = ctk.CTkEntry(self, width=260, placeholder_text="Password",
                                   show="*")
        self.e_pass.pack(pady=6)
        self.e_pass2 = None
        if first_run:
            self.e_pass2 = ctk.CTkEntry(self, width=260, show="*",
                                        placeholder_text="Confirm password")
            self.e_pass2.pack(pady=6)
            ctk.CTkLabel(self, text="Username: 3+ characters.  Password: 6+ characters.",
                         font=("Segoe UI", 11), text_color="gray40").pack(pady=(2, 0))
        ctk.CTkButton(self, text="Create Account" if first_run else "Sign In",
                      width=260, command=self.submit).pack(pady=18)
        self.bind("<Return>", lambda e: self.submit())
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.e_user.focus()

    def submit(self):
        user = self.e_user.get().strip()
        pw = self.e_pass.get()
        if self.first_run:
            if len(user) < 3 or not re.fullmatch(r"[A-Za-z0-9_.-]+", user):
                messagebox.showwarning("Setup", "Username must be 3+ characters "
                                       "(letters, digits, '.', '-', '_').")
                return
            if len(pw) < 6:
                messagebox.showwarning("Setup", "Password must be at least 6 characters.")
                return
            if pw != self.e_pass2.get():
                messagebox.showwarning("Setup", "The two passwords do not match.")
                return
            salt, digest = hash_password(pw)
            self.conn.execute("INSERT INTO users VALUES (?, ?, ?)", (user, salt, digest))
            self.conn.commit()
            self.finish(user)
            return
        row = self.conn.execute("SELECT salt, pw_hash FROM users WHERE username=?",
                                (user,)).fetchone()
        if row and verify_password(pw, *row):
            self.finish(user)
            return
        self.attempts += 1
        if self.attempts >= self.MAX_ATTEMPTS:
            messagebox.showerror("Login", "Too many failed attempts. The program will close.")
            self.destroy()
            return
        messagebox.showerror("Login Failed",
                             f"Wrong username or password "
                             f"({self.MAX_ATTEMPTS - self.attempts} attempt(s) left).")
        self.e_pass.delete(0, "end")

    def finish(self, user):
        self.ok, self.username = True, user
        self.destroy()


class ChangePasswordDialog(ctk.CTkToplevel):
    def __init__(self, master, conn, username):
        super().__init__(master)
        self.conn, self.username = conn, username
        self.title("Change Password")
        self.geometry("340x330")
        self.resizable(False, False)
        self.after(100, self.grab_set)
        self.entries = []
        for hint in ("Current password", "New password (6+ characters)",
                     "Confirm new password"):
            e = ctk.CTkEntry(self, width=250, placeholder_text=hint, show="*")
            e.pack(pady=(18 if not self.entries else 8, 0))
            self.entries.append(e)
        ctk.CTkButton(self, text="Save", width=250, command=self.save).pack(pady=22)

    def save(self):
        old, new, again = (e.get() for e in self.entries)
        row = self.conn.execute("SELECT salt, pw_hash FROM users WHERE username=?",
                                (self.username,)).fetchone()
        if not row or not verify_password(old, *row):
            messagebox.showerror("Change Password", "Current password is wrong.")
            return
        if len(new) < 6:
            messagebox.showwarning("Change Password", "New password must be at least 6 characters.")
            return
        if new != again:
            messagebox.showwarning("Change Password", "The new passwords do not match.")
            return
        salt, digest = hash_password(new)
        self.conn.execute("UPDATE users SET salt=?, pw_hash=? WHERE username=?",
                          (salt, digest, self.username))
        self.conn.commit()
        messagebox.showinfo("Change Password", "Password changed successfully.")
        self.destroy()


# =====================================================================
#  Main window
# =====================================================================
class SchoolApp(ctk.CTk):
    def __init__(self, username="admin"):
        super().__init__()
        self.username = username
        self.title("School Management System")
        self.geometry("1450x720")
        self.minsize(1250, 640)

        self.conn = sqlite3.connect(DB_PATH)
        self.panels = []
        self.style_treeview()

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self.build_header()

        # one tab per module; each tab holds a Panel
        self.tabs = ctk.CTkTabview(self, command=self.refresh_all)
        self.tabs.grid(row=1, column=0, sticky="nsew", padx=15, pady=(5, 15))
        for cfg in MODULES:                     # Teachers must come before Courses
            tab = self.tabs.add(cfg["tab"])
            panel = Panel(tab, self.conn, cfg)
            panel.pack(fill="both", expand=True)
            self.panels.append(panel)

        dash_tab = self.tabs.add("Dashboard")
        self.dashboard = Dashboard(dash_tab, self.conn)
        self.dashboard.pack(fill="both", expand=True)

        self.protocol("WM_DELETE_WINDOW", self.on_close)

    def style_treeview(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Treeview", rowheight=30, font=("Segoe UI", 10),
                        background="white", fieldbackground="white",
                        borderwidth=0)
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"),
                        background=PRIMARY, foreground="white",
                        relief="flat", padding=6)
        style.map("Treeview", background=[("selected", "#3a7ebf")],
                  foreground=[("selected", "white")])
        style.map("Treeview.Heading", background=[("active", PRIMARY_HOVER)])

    def build_header(self):
        header = ctk.CTkFrame(self, fg_color=PRIMARY, corner_radius=0)
        header.grid(row=0, column=0, sticky="ew")
        ctk.CTkLabel(header, text="\U0001F393  School Management System",
                     font=("Segoe UI", 26, "bold"), text_color="white"
                     ).grid(row=0, column=0, padx=20, pady=(12, 0), sticky="w")
        header.grid_columnconfigure(0, weight=1)
        ctk.CTkButton(header, text="Backup Database", width=140, fg_color=PRIMARY_HOVER,
                      hover_color=GRAY_HOVER, command=self.backup_db
                      ).grid(row=0, column=1, rowspan=2, padx=(10, 6))
        ctk.CTkButton(header, text="Change Password", width=140,
                      fg_color=PRIMARY_HOVER, hover_color=GRAY_HOVER,
                      command=lambda: ChangePasswordDialog(self, self.conn, self.username)
                      ).grid(row=0, column=2, rowspan=2, padx=(0, 20))
        ctk.CTkLabel(header, text=f"Signed in as {self.username}  |  "
                                  "students, teachers, staff, courses and timetable in one place",
                     font=("Segoe UI", 12), text_color="#cfe0f1"
                     ).grid(row=1, column=0, padx=22, pady=(0, 10), sticky="w")

    def backup_db(self):
        """Copy the live database to a file the user chooses."""
        path = filedialog.asksaveasfilename(
            title="Backup database", defaultextension=".db",
            initialfile=f"school_backup_{datetime.now():%Y%m%d_%H%M}.db",
            filetypes=[("SQLite database", "*.db")])
        if not path:
            return
        try:
            dest = sqlite3.connect(path)
            with dest:
                self.conn.backup(dest)
            dest.close()
        except (OSError, sqlite3.Error) as exc:
            messagebox.showerror("Backup Failed", str(exc))
            return
        messagebox.showinfo("Backup", f"Database saved to:\n{path}")

    def refresh_all(self):
        """Called when the user switches tab: reload lists and tables."""
        for panel in self.panels:
            panel.refresh_choices()
            panel.load_records()
        self.dashboard.refresh()

    def on_close(self):
        self.conn.close()
        self.destroy()


def main():
    conn = sqlite3.connect(DB_PATH)
    ensure_users_table(conn)
    first_run = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
    login = LoginWindow(conn, first_run)
    login.mainloop()
    ok, username = login.ok, login.username
    conn.close()
    if ok:                                   # only open the app after a good login
        SchoolApp(username).mainloop()


if __name__ == "__main__":
    main()
