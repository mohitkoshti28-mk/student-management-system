import os
import sqlite3
import psycopg2
from flask import Flask, render_template, request, redirect, session
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(__name__,
            template_folder=os.path.join(BASE_DIR, 'templates'),
            static_folder=os.path.join(BASE_DIR, 'static'))

app.secret_key = os.environ.get('SECRET_KEY', 'student_system_secret_key_99')
ADMIN_USER = "admin"
ADMIN_PASS = os.environ.get('ADMIN_PASS', 'Mohit282510')

DATABASE_URL = os.environ.get('DATABASE_URL')

def get_db():
    if DATABASE_URL:
        return psycopg2.connect(DATABASE_URL)
    return sqlite3.connect(os.path.join(BASE_DIR, 'students.db'))

def init_db():
    conn = get_db()
    cursor = conn.cursor()
    if DATABASE_URL:
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS students (
                roll_no TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                course TEXT NOT NULL,
                phone TEXT,
                email TEXT,
                marks TEXT,
                updated_by TEXT
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id SERIAL PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL
            )
        ''')
    else:
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS students (
                roll_no TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                course TEXT NOT NULL,
                phone TEXT,
                email TEXT,
                marks TEXT,
                updated_by TEXT
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL
            )
        ''')
    conn.commit()
    conn.close()

init_db()

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    error = None
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password'].strip()
        if username.lower() == ADMIN_USER:
            error = "यह यूज़रनेम आरक्षित है, कृपया दूसरा चुनें।"
        else:
            hashed_pw = generate_password_hash(password)
            conn = get_db()
            cursor = conn.cursor()
            p = '%s' if DATABASE_URL else '?'
            try:
                cursor.execute(f"INSERT INTO users (username, password) VALUES ({p}, {p})", (username, hashed_pw))
                conn.commit()
                conn.close()
                return redirect('/login')
            except Exception:
                conn.rollback()
                conn.close()
                error = "यह यूज़रनेम पहले से मौजूद है!"
    return render_template('register.html', error=error)

@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password'].strip()
        if username.lower() == ADMIN_USER and password == ADMIN_PASS:
            session['logged_in'] = True
            session['role'] = 'admin'
            session['username'] = 'Admin'
            return redirect('/')
        conn = get_db()
        cursor = conn.cursor()
        p = '%s' if DATABASE_URL else '?'
        cursor.execute(f"SELECT password FROM users WHERE username = {p}", (username,))
        user = cursor.fetchone()
        conn.close()
        if user and check_password_hash(user[0], password):
            session['logged_in'] = True
            session['role'] = 'user'
            session['username'] = username
            return redirect('/students')
        else:
            error = "गलत यूज़रनेम या पासवर्ड!"
    return render_template('login.html', error=error)

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/')

@app.route('/students')
def students_page():
    if not session.get('logged_in'):
        return redirect('/login')
    search_query = request.args.get('search', '')
    conn = get_db()
    cursor = conn.cursor()
    p = '%s' if DATABASE_URL else '?'
    if search_query:
        cursor.execute(f"SELECT * FROM students WHERE roll_no LIKE {p} OR name LIKE {p}", 
                       ('%' + search_query + '%', '%' + search_query + '%'))
    else:
        cursor.execute("SELECT * FROM students")
    students = cursor.fetchall()
    conn.close()
    return render_template('students.html', students=students, search_query=search_query)

@app.route('/student/<roll_no>')
def student_profile(roll_no):
    if not session.get('logged_in'):
        return redirect('/login')
    conn = get_db()
    cursor = conn.cursor()
    p = '%s' if DATABASE_URL else '?'
    cursor.execute(f"SELECT * FROM students WHERE roll_no = {p}", (roll_no,))
    student = cursor.fetchone()
    conn.close()
    if not student:
        return "Student नहीं मिला!", 404
    return render_template('profile.html', student=student)

@app.route('/users')
def manage_users():
    if session.get('role') != 'admin':
        return redirect('/login')
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, username FROM users")
    users = cursor.fetchall()
    conn.close()
    return render_template('users.html', users=users)

@app.route('/delete_user/<int:user_id>')
def delete_user(user_id):
    if session.get('role') != 'admin':
        return redirect('/login')
    conn = get_db()
    cursor = conn.cursor()
    p = '%s' if DATABASE_URL else '?'
    cursor.execute(f"DELETE FROM users WHERE id = {p}", (user_id,))
    conn.commit()
    conn.close()
    return redirect('/users')

@app.route('/add', methods=['POST'])
def add_student():
    if not session.get('logged_in'):
        return redirect('/login')
    current_user = session.get('username', 'Admin')
    conn = get_db()
    cursor = conn.cursor()
    if DATABASE_URL:
        cursor.execute("""
            INSERT INTO students (roll_no, name, course, phone, email, marks, updated_by) 
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (roll_no) DO UPDATE SET 
            name = EXCLUDED.name, course = EXCLUDED.course, phone = EXCLUDED.phone, 
            email = EXCLUDED.email, marks = EXCLUDED.marks, updated_by = EXCLUDED.updated_by
        """, (request.form['roll_no'], request.form['name'], request.form['course'],
              request.form['phone'], request.form['email'], request.form['marks'], current_user))
    else:
        cursor.execute("""
            INSERT OR REPLACE INTO students (roll_no, name, course, phone, email, marks, updated_by) 
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (request.form['roll_no'], request.form['name'], request.form['course'],
              request.form['phone'], request.form['email'], request.form['marks'], current_user))
    conn.commit()
    conn.close()
    return redirect('/students')

@app.route('/edit/<roll_no>', methods=['GET', 'POST'])
def edit_student(roll_no):
    if not session.get('logged_in'):
        return redirect('/login')
    conn = get_db()
    cursor = conn.cursor()
    p = '%s' if DATABASE_URL else '?'
    if request.method == 'POST':
        current_user = session.get('username', 'Admin')
        cursor.execute(f"""
            UPDATE students 
            SET name = {p}, course = {p}, phone = {p}, email = {p}, marks = {p}, updated_by = {p} 
            WHERE roll_no = {p}
        """, (request.form['name'], request.form['course'], request.form['phone'], 
              request.form['email'], request.form['marks'], current_user, roll_no))
        conn.commit()
        conn.close()
        return redirect('/students')
    cursor.execute(f"SELECT * FROM students WHERE roll_no = {p}", (roll_no,))
    student = cursor.fetchone()
    conn.close()
    return render_template('edit.html', student=student)

@app.route('/delete/<roll_no>')
def delete_student(roll_no):
    if session.get('role') != 'admin':
        return redirect('/login')
    conn = get_db()
    cursor = conn.cursor()
    p = '%s' if DATABASE_URL else '?'
    cursor.execute(f"DELETE FROM students WHERE roll_no = {p}", (roll_no,))
    conn.commit()
    conn.close()
    return redirect('/students')

if __name__ == '__main__':
    app.run(debug=True)
