# Our School Management System

We're assigned to school management system, and this is our project. Running a school means answering small questions all day. Who teaches Grade 9 Physics? Was this student here on Monday? How did they do in Term 1?

We built our desktop app so those answers live in one place instead of in separate notebooks and spreadsheets. We wrote it in Python with CustomTkinter and SQLite, and your records stay on your own computer.

## Our features

| Tab | What it's for |
|---|---|
| **Students** | Keep each student's ID, name, gender, age, class (Grade 1–12), phone and email |
| **Teachers** | Record each teacher's subject, qualification and contact details |
| **Staff** | Manage other employees, such as the principal, librarian or nurse |
| **Courses** | Create courses for a grade, assign a teacher and set the periods per week |
| **Enrollment** | Sign students up for courses |
| **Timetable** | Plan lessons by day (Monday–Friday), period (1–8) and room |
| **Attendance** | Mark students Present, Absent or Late |
| **Results** | Enter scores for Term 1 and Term 2 |
| **Dashboard** | See totals, attendance rate, average score and the top five students |

In the record tabs we let you add, edit, delete, search and sort, and export what's on screen to a CSV file. From the Dashboard, you can also save a report card for any student.

## How we suggest you start

Some records depend on others, so we recommend this order:

1. **Add a teacher** (for example, ID `T001`).
2. **Create a course** and assign that teacher to it.
3. **Register a student** in the same grade as the course.
4. **Enroll** the student in the course.
5. Now you can **schedule lessons, take attendance and enter scores**.

Open the **Dashboard** to see it all add up.

## How we help you avoid mistakes

- We don't let a teacher or class have two lessons in the same period, or a room be double-booked.
- We only let students be enrolled in, or given results for, courses from their own grade.
- We block attendance for a future date, or twice for the same student on one day.
- We won't delete a teacher who still has courses until those courses are reassigned or removed.
- When you delete a student, we also remove their enrollments, attendance and results. When you delete a course, we remove its enrollments, results and timetable slots.

## Our grading

We fill in the letter grade automatically from the score.

| Score | 90–100 | 80–89 | 70–79 | 60–69 | Below 60 |
|---|---|---|---|---|---|
| **Grade** | A | B | C | D | F |

On the Dashboard, we count students marked Late as having attended.

## Try it yourself

We built this project in **Visual Studio**. SQLite comes with Python (`sqlite3`), so the only extra package you need is CustomTkinter.

1. In the Visual Studio Installer, add the **Python development** workload.
2. Download our project, then in Visual Studio choose **Open a local folder** and select it.
3. Open the **Python Environments** window, pick your Python 3 environment and install `customtkinter`.
4. Open `school_management_system3.py` and run it.

Prefer a terminal? Run these in the project folder:

```
python -m pip install customtkinter
python school_management_system3.py
```

The first time you run it, we'll ask you to create an administrator account (username of at least 3 characters, password of at least 6). After that, just sign in. We close the app after 5 failed attempts.

## Our database

We save everything in `school_system.db`, next to the program file. The app creates it on first launch. Use **Backup Database** before moving the project or making big changes, and don't rename or delete the file while the app is running.

We never store passwords as plain text. We save them as salted PBKDF2-HMAC-SHA256 hashes.

## Our project files

```
School-Management-System/
├── school_management_system3.py
├── school_system.db        (created on first run)
└── README.md
```

## Our team

| Name | ID |
|---|---|
| Yadamtila Seife | 1732/18 |
| Merjan Meymun | 1120/18 |
| Natnael Abera | 1282/18 |
| Tamni Tesfaye | 1592/18 |
| Yidnekachew Habte | 1767/18 |
