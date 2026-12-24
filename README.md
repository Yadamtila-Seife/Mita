School Management System

A desktop app for keeping a school's records in one place. We built it with Python, CustomTkinter and SQLite, so it runs on your own computer with no server to set up.

Contents

• What you can do with it
• Running it
• How to use it
• Rules the app enforces
• How we put it together
• What it doesn't do yet
• Group members

What you can do with it

Each job has its own tab:

Tab
What we use it for
Students
Name, gender, age, grade (1–12), phone and email
Teachers
Subject, qualification and contact details
Staff
Other employees, such as the principal, librarian or nurse
Courses
Course name, grade, teacher and periods per week
Enrollment
Which student takes which course
Timetable
Day (Monday–Friday), period (1–8) and room
Attendance
Present, Absent or Late, with an optional remark
Results
Scores for Term 1 and Term 2
Dashboard
Totals, attendance rate, average score and top 5 students

You can also export tables and report cards to CSV, back up the database and change your password.

Running it

You need Python 3.

1. Download or clone this repository.
2. Install the one extra library: pip install customtkinter
3. Start the app: python school_management_system.py

On some Linux systems Tkinter is installed separately (sudo apt install python3-tk).

The first time you open it, you create an admin account (username of 3+ characters, password of 6+). After that you just sign in. The database file, school_system.db, is created next to the script.

How to use it

Where to start

Some records depend on others, so this order works best:

1. Add teachers
2. Add courses and give each one a teacher
3. Add students
4. Enroll them, then set up the timetable, attendance and results

Working with records

• Add: fill in the form and click Register.
• Edit: click a row, change the details and click Update. IDs can't be changed.
• Delete: select one or more rows and click Delete. There's also Delete All Records, and both ask you to confirm.
• Search: search all searchable columns or pick one. Show All brings everything back.
• Sort: click a column heading, and click again to reverse it.
• Export: Export CSV saves the rows currently on screen.

Grades

Letter grades are worked out from the score, so they always match.

Score    Grades
90–100     A
80–89      B
70–79      C
60–69      D
Below 60   F

Report cards

On the Dashboard, choose a student and click Export Report Card (CSV). It includes their details, results, average and attendance summary.

Rules the app enforces

We didn't want bad data slipping in, so:

• Required fields can't be left empty
• Emails, phone numbers, dates, ages and scores are checked before saving
• IDs and emails can't be duplicated within a list
• Students can only take courses from their own grade
• A teacher, class or room can't be double-booked
• Attendance can't be marked for a future date, and each student gets one entry per day
• A teacher who still has courses can't be deleted
• Deleting a student also removes their enrollments, attendance and results
• Deleting a course also removes its enrollments, results and timetable slots

How we put it together

• One reusable panel: the record tabs share the same form, search bar and table code. Each tab is described by a short list of fields.
• SQLite storage: records stay saved after you close the app.
• Names stay in sync: renaming a student, teacher or course updates the records linked to it.
• Safer passwords: they are salted and hashed (PBKDF2-SHA256), never saved as plain text. The app closes after 5 failed sign-ins.

What it doesn't do yet

• It runs on one computer and isn't shared over a network
• There are no separate logins for teachers or students
• The database isn't encrypted, so keep the file somewhere safe
• You can back up the database, but there's no restore button

Group members

Name               ID
1.Yadamtila Seife-1732/18
2.Merjan Meymun-1120/18
3.Natnael Abera-1282/18
4.Tamni Tesfaye-1592/18
5.Yidnekachew Habte-1767/18
