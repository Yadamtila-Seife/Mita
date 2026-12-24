Desktop school management system built with Python, CustomTkinter and SQLite.

A desktop-based **School Management System** built with Python. The application provides a graphical interface for managing school records, monitoring attendance and academic performance, and exporting reports. It uses **CustomTkinter** for the interface and **SQLite** for local data storage.

## Features

- **Administrator login**
  - Create an administrator account on the first launch.
  - Sign in on later launches.
  - Change the administrator password.
  - Passwords are stored as salted PBKDF2-HMAC-SHA256 hashes.

- **Student management**
  - Register, view, search, update, and delete student records.
  - Store student ID, name, gender, age, class, phone number, and email.

- **Teacher management**
  - Manage teacher details, including subject and qualification.

- **Staff management**
  - Manage other school employees and their roles.

- **Course management**
  - Create and manage courses, assign teachers, and associate courses with grades/classes.

- **Enrollment management**
  - Register students in courses.

- **Timetable management**
  - Schedule courses by weekday, period, and room.
  - Check for timetable conflicts involving teachers and classes.

- **Attendance management**
  - Record student attendance as Present, Absent, or Late.
  - Prevent attendance records from being entered for future dates.

- **Results management**
  - Record student scores for courses and terms.
  - Automatically assign letter grades based on scores:
    - 90–100: A
    - 80–89: B
    - 70–79: C
    - 60–69: D
    - Below 60: F
  - Check that a student's course belongs to the student's class.

- **Dashboard and reports**
  - View totals for students, teachers, staff, courses, and attendance records.
  - View the attendance rate and average score.
  - See the top students by average score.
  - Export an individual student's report card as a CSV file.

- **Search, sorting, and export**
  - Search records and sort table columns.
  - Export records from management tables to CSV files.

- **Database backup**
  - Create a backup of the SQLite database from the application.

## Technologies Used

- **Python 3**
- **CustomTkinter** – graphical user interface
- **Tkinter / ttk** – dialogs and data tables
- **SQLite3** – database storage
- **CSV** – exporting records and report cards
- **hashlib and hmac** – password hashing and verification

## Requirements

- Python 3 installed on your computer.
- The `customtkinter` Python package.
- Tkinter, which is normally included with standard Python installations.

## Installation and Running

1. Develop this project.
2. Open a terminal in the project folder.
3. Install the required third-party package:

   ```bash
   python -m pip install customtkinter
   ```

4. Run the application:

   ```bash
   python school_management_system3.py
   ```

5. On the first launch, create an administrator username and password. On later launches, sign in with that account.

> If your Python command is `py` on Windows, you can use `py -m pip install customtkinter` and `py school_management_system3.py` instead.

## Database

The application automatically creates a SQLite database named `school_system.db` in the same folder as the Python program. The database stores administrator account information and school records.

Keep the database file safe. Use the application's **Backup Database** button to create a backup before moving the project or making major changes.

## Project Structure

```text
School-Management-System/
├── school_management_system3.py   # Main Python application
├── school_system.db               # Created automatically when the app runs
└── README.md                      # Project documentation
```

The database file may not exist until the application is launched for the first time.

## Project Group Members

The group members are listed in the order provided:

1. **Yadamtila Seife 1732/18**
2. **Merjan Meymun 1120/18**
3. **Natnael Abera 1282/18**
4. **Tamni Tesfaye 1592/18**
5. **Yidnekachew Habte**

## Notes

- This is a local desktop application; its SQLite database is stored on the computer where it runs.
- Do not delete or rename `school_system.db` while the application is using it.
- Exported CSV files can be opened with spreadsheet applications such as Microsoft Excel or LibreOffice Calc.
