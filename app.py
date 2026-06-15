from flask import Flask, render_template, request, redirect
from database import get_connection
from flask import send_file
import pandas as pd
from flask import session
from werkzeug.security import generate_password_hash, check_password_hash
from flask import jsonify
from datetime import datetime
import calendar
from datetime import date

app = Flask(__name__)
app.secret_key = "your_secret_key"

@app.route("/")
def home():
    return "Student Management System Running"


# Registeration #
@app.route('/register', methods=['GET','POST'])
def register():

    if request.method == 'POST':

        username = request.form['name']
        email = request.form['email']
        password = request.form['password'].strip()
        hashed_password = generate_password_hash(password).strip()

        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("INSERT INTO users (username, email, password) VALUES (%s, %s, %s)", (username, email, hashed_password))

        conn.commit()

        cursor.close()
        conn.close()

        return "User Registered Successfully"

    return render_template("register.html")


# Login #
@app.route('/login', methods=['GET','POST'])
def login():

    if request.method == 'POST':

        email = request.form['email'].strip()
        password = request.form['password'].strip()

        conn = get_connection()
        cursor = conn.cursor()

        query = "SELECT * FROM users WHERE email=%s"
        cursor.execute(query,(email,))

        user = cursor.fetchone()

        cursor.close()
        conn.close()

        if user and check_password_hash(user['password'], password):
            session['user_id'] = user['id']
            session['username'] = user['username']   
            session['role'] = user['role']           
            return redirect('/dashboard')
        else:
            return "Invalid Email or Password"

    return render_template("login.html")

@app.route('/forgot_password')
def forgot_password():
    return render_template('forgot_password.html')


@app.route('/reset_password', methods=['POST'])
def reset_password():
    email = request.form['email']

    return "Reset link sent (Demo only)"


# Dashboard Route
@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect('/login')

    conn = get_connection()
    cursor = conn.cursor()

    # ✅ Recent Students
    cursor.execute("""
    SELECT 
        students.id, 
        students.name, 
        students.student_class,
        students.email, 
        courses.course_name
    FROM students
    LEFT JOIN courses ON students.course_id = courses.id
    ORDER BY students.id DESC
    LIMIT 5
    """)
    recent_students = cursor.fetchall()

    # ✅ Total Students
    cursor.execute("SELECT COUNT(*) AS total FROM students")
    total_students = cursor.fetchone()['total']

    # ✅ Total Courses
    cursor.execute("SELECT COUNT(DISTINCT course_name) AS total FROM courses")
    total_courses = cursor.fetchone()['total']
    
    # ✅ Total Classes (unique)
    cursor.execute("SELECT COUNT(DISTINCT student_class) AS total FROM students")
    total_classes = cursor.fetchone()['total']

    # ✅ Attendance %
    cursor.execute("""
    SELECT 
        SUM(CASE WHEN status='Present' THEN 1 ELSE 0 END) * 100.0 / COUNT(*) AS percentage
    FROM attendance
    """)
    attendance = cursor.fetchone()['percentage']

    # Handle None
    if attendance is None:
        attendance = 0

    # ✅ Students per Class (Chart Data)
    cursor.execute("""
    SELECT student_class, COUNT(*) 
    FROM students 
    GROUP BY student_class
    """)
    class_data = cursor.fetchall()

    # ✅ Attendance Pie Chart Data (NEW - SAFE ADD)
    cursor.execute("""
    SELECT status, COUNT(*) as count
    FROM attendance
    GROUP BY status
    """)
    attendance_data = cursor.fetchall()

    present = 0
    absent = 0

    for row in attendance_data:
       if row['status'] == 'Present':
         present = row['count']
       elif row['status'] == 'Absent':
        absent = row['count']
    

    # ✅ Fixed class order
    class_order = [
    '8th', '9th', '10th', '11th', '12th',
    'First Year', 'Second Year', 'Third Year'
]

    # ✅ Convert DB result to dictionary
    data_dict = {}
    for row in class_data:
      class_name = row['student_class']
      count = list(row.values())[1]
      data_dict[class_name] = count

   # ✅ Build ordered lists
    labels = []
    values = []

    for cls in class_order:
      labels.append(cls)
      values.append(data_dict.get(cls, 0))



    cursor.close()
    conn.close()

    return render_template(
    'dashboard.html',
    recent_students=recent_students,
    total_students=total_students,
    total_courses=total_courses,
    total_classes=total_classes,
    attendance=round(attendance, 2),
    labels=labels,
    values=values,
    present=present,   # ✅ NEW
    absent=absent      # ✅ NEW
)
  
# Logout Route
@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')



# ==============================
# COURSES MANAGEMENT
# ==============================

@app.route('/courses')
def courses():
    if 'user_id' not in session:
       return redirect('/login')

    conn = get_connection()
    cursor = conn.cursor()

    query = "SELECT MIN(id) as id, course_name FROM courses GROUP BY course_name"
    cursor.execute(query)

    courses = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template("courses.html", courses=courses)


@app.route('/add_course', methods=['POST'])
def add_course():

    if 'user_id' not in session:
        return redirect('/login')

    if session.get('role') != 'admin':
        return "Access Denied"

    course_name = request.form['course_name']
    course_class = request.form['class']

    conn = get_connection()
    cursor = conn.cursor()

    query = "INSERT INTO courses (course_name, class) VALUES (%s, %s)"
    cursor.execute(query, (course_name, course_class))

    conn.commit()

    cursor.close()
    conn.close()

    return redirect('/courses')

@app.route('/get_courses')
def get_courses():
    class_name = request.args.get('class')

    conn = get_connection()
    cursor = conn.cursor()

    query = "SELECT id, course_name FROM courses WHERE class = %s"
    cursor.execute(query, (class_name,))

    data = cursor.fetchall()

    cursor.close()
    conn.close()

    return jsonify(data)


# ==============================
# STUDENTS MANAGEMENT
# ==============================

@app.route('/students')
def students():
    if 'user_id' not in session:
        return redirect('/login')

    # ✅ GET PARAMETERS
    search = request.args.get('search')
    selected_class = request.args.get('class')
    selected_course = request.args.get('course_id')

    conn = get_connection()
    cursor = conn.cursor()

    # ✅ BASE QUERY
    query = """
    SELECT students.*, courses.course_name
    FROM students
    LEFT JOIN courses ON students.course_id = courses.id
    """

    # ✅ CONDITIONS LIST
    conditions = []
    values = []

    # ✅ CLASS FILTER
    if selected_class:
        conditions.append("students.student_class = %s")
        values.append(selected_class)

    # ✅ COURSE FILTER
    if selected_course:
        conditions.append("students.course_id = %s")
        values.append(selected_course)

    # ✅ SEARCH FILTER (COMBINED)
    if search:
        conditions.append("""
        (students.name LIKE %s 
        OR students.email LIKE %s 
        OR students.phone LIKE %s)
        """)
        value = "%" + search + "%"
        values.extend([value, value, value])

    # ✅ FINAL QUERY BUILD
    if conditions:
        query += " WHERE " + " AND ".join(conditions)

    cursor.execute(query, tuple(values))
    students = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template(
        "students.html",
        students=students,
        selected_class=selected_class,
        selected_course=selected_course,
        search=search
    )

    
# ✅ Add Student page
@app.route('/add_student_page')
def add_student_page():
    if 'user_id' not in session:
        return redirect('/login')
    
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM courses")
    courses = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template('add_student.html', courses=courses)


# ✅ Add Student
@app.route('/add_student', methods=['POST'])
def add_student():
    if 'user_id' not in session:
        return redirect('/login')
    
    if session.get('role') != 'admin':
        return "Access Denied"

    name = request.form['name']
    student_class = request.form['student_class']
    email = request.form['email']
    phone = request.form['phone']
    course_id = request.form['course_id']

    if course_id == "":
        course_id = None

    conn = get_connection()
    cursor = conn.cursor()

    query = """
    INSERT INTO students (name, student_class, email, phone, course_id)
    VALUES (%s,%s,%s,%s,%s)
    """

    cursor.execute(query, (name, student_class, email, phone, course_id))

    conn.commit()

    cursor.close()
    conn.close()

    return redirect('/students')



# EDIT STUDENT 

@app.route("/edit_student/<int:id>")
def edit_student(id):
    if 'user_id' not in session:
        return redirect('/login')

    conn = get_connection()
    cursor = conn.cursor()

    # student fetch
    query = "SELECT * FROM students WHERE id=%s"
    cursor.execute(query, (id,))
    student = cursor.fetchone()

    cursor.close()
    conn.close()

    return render_template("edit_student.html", student=student, courses=courses)


@app.route("/update_student", methods=["POST"])
def update_student():
    if 'user_id' not in session:
       return redirect('/login')
    
    if session.get('role') != 'admin':
        return "Access Denied"

    id = request.form["id"]
    name = request.form["name"]
    student_class = request.form["student_class"]
    email = request.form["email"]
    phone = request.form["phone"]
    course_id = request.form["course_id"]

    if course_id == "":
        course_id = None

    conn = get_connection()
    cursor = conn.cursor()

    query = """
    UPDATE students
    SET name=%s, student_class=%s, email=%s, phone=%s, course_id=%s
    WHERE id=%s
    """

    cursor.execute(query,(name, student_class, email, phone, course_id, id))
    conn.commit()

    cursor.close()
    conn.close()

    return redirect("/students")


# DELETE
@app.route('/delete_student/<int:id>')
def delete_student(id):
    if 'user_id' not in session:
        return redirect('/login')
    
    if session.get('role') != 'admin':
        return "Access Denied"

    conn = get_connection()
    cursor = conn.cursor()

    query = "DELETE FROM students WHERE id=%s"
    cursor.execute(query, (id,))

    conn.commit()

    cursor.close()
    conn.close()

    return redirect('/students')

# ==============================
# STUDENT INDIVIDUAL ATTENDANCE
# ==============================

@app.route('/student_attendance/<int:id>')
def student_attendance(id):

    if 'user_id' not in session:
        return redirect('/login')

    conn = get_connection()
    cursor = conn.cursor()
    # ✅ Get month from URL

    selected_month = request.args.get('month')

    # ✅ Default current month

    if not selected_month:
       selected_month = datetime.now().strftime("%Y-%m")


    # ✅ Student details (dictionary)
    cursor.execute("""
        SELECT 
            students.name,
            students.student_class,
            courses.course_name
        FROM students
        LEFT JOIN courses ON students.course_id = courses.id
        WHERE students.id = %s
    """, (id,))
    
    student = cursor.fetchone()
    if not student:
        cursor.close()
        conn.close()
        return "Student not found"

    # ✅ Extract year and month

    year, month = selected_month.split('-')

    year = int(year)
    month = int(month)

    # previous month
    prev_month = month - 1
    prev_year = year

    if prev_month == 0:
       prev_month = 12
       prev_year -= 1

    prev_month_str = f"{prev_year}-{prev_month:02d}"

    # next month
    next_month = month + 1
    next_year = year

    if next_month == 13:
       next_month = 1
       next_year += 1

    next_month_str = f"{next_year}-{next_month:02d}"

    # month range
    last_day = calendar.monthrange(year, month)[1]

    # ✅ ADD THIS (calendar alignment)
    first_day = date(year, month, 1)
    start_day = first_day.weekday()
    start_day = (start_day + 1) % 7

    # ✅ Fetch holidays (date + name)
    cursor.execute("""
       SELECT date, description FROM holidays
       WHERE MONTH(date) = %s AND YEAR(date) = %s
     """, (month, year))

    holiday_data = cursor.fetchall()

    # convert to dictionary
    holiday_dict = {}

    for h in holiday_data:
        holiday_dict[h['date'].strftime("%Y-%m-%d")] = h['description']


    # ✅ Attendance data
    cursor.execute("""
        SELECT date, status
        FROM attendance
        WHERE student_id = %s
        AND MONTH(date) = %s
        AND YEAR(date) = %s
        ORDER BY date DESC
   """, (id, month, year))
    
    attendance = cursor.fetchall()

    # convert attendance to dict
    attendance_dict = {}

    for row in attendance:
        date_str = row['date'].strftime("%Y-%m-%d")
        attendance_dict[date_str] = row['status']

    # ✅ Final Status Logic (Holiday > Sunday > Present/Absent)

    today = date.today()
    calendar_data = []

    for day in range(1, last_day + 1):
        current_date = date(year, month, day)
        date_str = current_date.strftime("%Y-%m-%d")

        # Priority logic
        # Future date (sabse pehle check)
        if current_date > today:
           status = "Future"

        # Holiday
        elif date_str in holiday_dict:
             holiday_name = holiday_dict[date_str]
             status = f"Holiday ({holiday_name})"

        # Sunday
        elif current_date.weekday() == 6:
             status = "Sunday"

        # Attendance exists
        elif date_str in attendance_dict:
             status = attendance_dict[date_str]

        # Not marked (IMPORTANT CHANGE)
        else:
            status = "Not_Marked"

        is_today = (current_date == today)

        calendar_data.append({
           "date": date_str,
           "status": status,
           "is_today": is_today
        })

        
             
    # ✅ Calculate summary

    present_count = 0
    absent_count = 0

    for row in calendar_data:
      if row['status'] == 'Present':
         present_count += 1
      elif row['status'] == 'Absent':
        absent_count += 1

    total_days = present_count + absent_count

    # ✅ Avoid division error

    if total_days > 0:
        percentage = (present_count / total_days) * 100
    else:
        percentage = 0


    cursor.close()
    conn.close()

    return render_template(
        'student_attendance.html',
         student=student,
         attendance=calendar_data,
         selected_month=selected_month,
         present_count=present_count,
         absent_count=absent_count,
         total_days=total_days,
         percentage=round(percentage, 2),
         start_day=start_day,
         prev_month=prev_month_str,
         next_month=next_month_str
    )

# Attendance Route
@app.route('/attendance')
def attendance():
    if 'user_id' not in session:
        return redirect('/login')
    conn = get_connection()
    cursor = conn.cursor()

    #  Students fetch (same)
    cursor.execute("SELECT * FROM students")
    students = cursor.fetchall()

    #  NEW: get date from URL
    selected_date = request.args.get('date')

    if selected_date:
        #  filter by date
        cursor.execute("""
        SELECT attendance.id, students.name, attendance.date, attendance.status
        FROM attendance
        JOIN students ON attendance.student_id = students.id
        WHERE attendance.date = %s
        ORDER BY attendance.date DESC
        """, (selected_date,))
    else:
        #  show all (same as before)
        cursor.execute("""
        SELECT attendance.id, students.name, attendance.date, attendance.status
        FROM attendance
        JOIN students ON attendance.student_id = students.id
        ORDER BY attendance.date DESC
        """)

    attendance_data = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template(
        'attendance.html',
        students=students,
        attendance_data=attendance_data,
        selected_date=selected_date   #  important
    )

    

# mark_attendance Route
@app.route('/mark_attendance', methods=['POST'])
def mark_attendance():
    if 'user_id' not in session:
        return redirect('/login')
    if session.get('role') != 'admin':
        return "Access Denied"
    
    conn = get_connection()
    cursor = conn.cursor()

    from datetime import date
    today = date.today()
    today_str = today.strftime('%Y-%m-%d')   #  FIX

    form_data = request.form

    for key in form_data:
        if key.startswith("status_"):
            student_id = key.split("_")[1]
            status = form_data[key]

            # check
            cursor.execute(
                "SELECT * FROM attendance WHERE student_id=%s AND date=%s",
                (student_id, today_str)   #  FIX
            )

            existing = cursor.fetchone()

            if existing:
                # update
                cursor.execute(
                    "UPDATE attendance SET status=%s WHERE student_id=%s AND date=%s",
                    (status, student_id, today_str)   #  FIX
                )
            else:
                # insert
                cursor.execute(
                    "INSERT INTO attendance (student_id, date, status) VALUES (%s, %s, %s)",
                    (student_id, today_str, status)   #  FIX
                )

    conn.commit()
    cursor.close()
    conn.close()

    return redirect('/attendance')



# EXPORT ATTENDANCE TO EXCEL

@app.route('/export_attendance')
def export_attendance():
    if 'user_id' not in session:
        return redirect('/login')

    conn = get_connection()
    cursor = conn.cursor()

    # ✅ NEW: get date from URL
    selected_date = request.args.get('date')

    if selected_date:
        # ✅ filter by date
        query = """
        SELECT 
            students.id AS student_id,
            students.name AS student_name,
            attendance.date,
            attendance.status
        FROM attendance
        LEFT JOIN students ON attendance.student_id = students.id
        WHERE attendance.date = %s
        ORDER BY attendance.date DESC
        """
        cursor.execute(query, (selected_date,))
    else:
        # ✅ show all
        query = """
        SELECT 
            students.id AS student_id,
            students.name AS student_name,
            attendance.date,
            attendance.status
        FROM attendance
        LEFT JOIN students ON attendance.student_id = students.id
        ORDER BY attendance.date DESC
        """
        cursor.execute(query)

    data = cursor.fetchall()
    
    cursor.close()
    conn.close()

    df = pd.DataFrame(data)
    if not data:
     return "No attendance data found"

    file_path = "attendance.xlsx"

    with pd.ExcelWriter(file_path, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Attendance')

        worksheet = writer.sheets['Attendance']

        max_width = 30

        for column in worksheet.columns:
            max_length = 0
            column_letter = column[0].column_letter

            for cell in column:
                if cell.value:
                    max_length = max(max_length, len(str(cell.value)))

            adjusted_width = min(max_length + 5, max_width)
            worksheet.column_dimensions[column_letter].width = adjusted_width

    return send_file(file_path, as_attachment=True)



# EXPORT STUDENT MONTHLY ATTENDANCE


@app.route('/export_student_monthly/<int:id>')
def export_student_monthly(id):

    if 'user_id' not in session:
        return redirect('/login')

    selected_month = request.args.get('month')

    if not selected_month:
        selected_month = datetime.now().strftime("%Y-%m")

    year, month = selected_month.split('-')
    year = int(year)
    month = int(month)

    conn = get_connection()
    cursor = conn.cursor()

    # ✅ FULL student info (IMPORTANT FIX)
    cursor.execute("""
        SELECT students.name, students.student_class, courses.course_name
        FROM students
        LEFT JOIN courses ON students.course_id = courses.id
        WHERE students.id=%s
    """, (id,))
    student = cursor.fetchone()

    last_day = calendar.monthrange(year, month)[1]

    # holidays
    cursor.execute("""
        SELECT date, description FROM holidays
        WHERE MONTH(date)=%s AND YEAR(date)=%s
    """, (month, year))
    holidays = cursor.fetchall()

    holiday_dict = {
        h['date'].strftime("%Y-%m-%d"): h['description']
        for h in holidays
    }

    # attendance
    cursor.execute("""
        SELECT date, status FROM attendance
        WHERE student_id=%s AND MONTH(date)=%s AND YEAR(date)=%s
    """, (id, month, year))
    attendance = cursor.fetchall()

    attendance_dict = {
        row['date'].strftime("%Y-%m-%d"): row['status']
        for row in attendance
    }

    today = date.today()
    data = []

    for day in range(1, last_day + 1):
        current_date = date(year, month, day)
        date_str = current_date.strftime("%Y-%m-%d")

        if current_date > today:
            status = "Future"
        elif date_str in holiday_dict:
            status = f"Holiday ({holiday_dict[date_str]})"
        elif current_date.weekday() == 6:
            status = "Sunday"
        elif date_str in attendance_dict:
            status = attendance_dict[date_str]
        else:
            status = "Not Marked"

        data.append({
            "Date": current_date.strftime("%d %b %Y"),  # ✅ FIXED FORMAT
            "Status": status
        })

    df = pd.DataFrame(data)

    file_name = f"{student['name']}_attendance_{selected_month}.xlsx"

    # ================= EXCEL FORMAT =================
    from openpyxl.styles import Font, PatternFill, Alignment

    with pd.ExcelWriter(file_name, engine='openpyxl') as writer:

        df.to_excel(writer, index=False, startrow=5)

        sheet = writer.sheets['Sheet1']

        # ===== STUDENT INFO =====
        sheet['A1'] = f"Student Name: {student['name']}"
        sheet['A2'] = f"Class: {student['student_class']}"
        sheet['A3'] = f"Course: {student['course_name']}"

        # ===== COLUMN WIDTH =====
        sheet.column_dimensions['A'].width = 18
        sheet.column_dimensions['B'].width = 35

        # ===== HEADER STYLE =====
        header_font = Font(bold=True, color="000000")
        header_fill = PatternFill(start_color="E5E7EB", fill_type="solid")

        for cell in sheet[6]:
            cell.font = header_font
            cell.fill = header_fill

        # ===== ALIGNMENT =====
        for row in sheet.iter_rows(min_row=6, max_row=6+len(df)):
            for cell in row:
                cell.alignment = Alignment(vertical="center")

        # ===== COLOR STYLING (SAFE) =====
        for i, row in enumerate(data, start=7):

            status = row["Status"]

            if "Present" in status:
                sheet[f'B{i}'].fill = PatternFill(start_color="22C55E", fill_type="solid")

            elif "Absent" in status:
                sheet[f'B{i}'].fill = PatternFill(start_color="EF4444", fill_type="solid")

            

    cursor.close()
    conn.close()

    return send_file(file_name, as_attachment=True)

    
      




    

    

   
if __name__ == "__main__":
    app.run(debug=True) 