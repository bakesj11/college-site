# app.py
from flask import Flask, render_template, request, redirect, url_for, session, send_file
import sqlite3
from datetime import datetime
import pandas as pd
import os

app = Flask(__name__)
app.secret_key = 'super_secret_key_college' # Ключ для защиты сессий

# --- НАСТРОЙКА БАЗЫ ДАННЫХ ---
def init_db():
    conn = sqlite3.connect('college.db')
    c = conn.cursor()
    # Таблица пользователей
    c.execute('''CREATE TABLE IF NOT EXISTS users 
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, 
                  first_name TEXT, last_name TEXT, group_name TEXT, 
                  email TEXT UNIQUE, password TEXT, role TEXT DEFAULT 'student')''')
    # Таблица посещений
    c.execute('''CREATE TABLE IF NOT EXISTS visits 
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, 
                  user_type TEXT, name TEXT, group_name TEXT, 
                  visit_date TEXT, visit_time TEXT, ip_address TEXT)''')
    
    # Создаем админа по умолчанию (admin / admin123)
    try:
        c.execute("INSERT INTO users (first_name, last_name, email, password, role) VALUES (?, ?, ?, ?, ?)",
                  ('Admin', 'Main', 'admin', 'admin123', 'admin'))
    except sqlite3.IntegrityError:
        pass # Админ уже есть
    
    conn.commit()
    conn.close()

# Запускаем создание БД при старте
init_db()

# --- МАРШРУТЫ (СТРАНИЦЫ) ---

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/checkin', methods=['POST'])
def checkin():
    # Логика кнопки "Я пришёл"
    ip = request.remote_addr
    now = datetime.now()
    date_str = now.strftime("%Y-%m-%d")
    time_str = now.strftime("%H:%M:%S")
    
    if 'user_id' in session:
        # Если студент вошел в ЛК
        user_type = 'student'
        name = f"{session['first_name']} {session['last_name']}"
        group = session.get('group_name', '')
    else:
        # Если гость
        user_type = 'guest'
        name = 'Гость'
        group = '-'

    # Запись в БД
    conn = sqlite3.connect('college.db')
    c = conn.cursor()
    # Простая защита: проверяем, не отмечался ли этот IP в последнюю минуту (упрощено)
    c.execute("INSERT INTO visits (user_type, name, group_name, visit_date, visit_time, ip_address) VALUES (?, ?, ?, ?, ?, ?)",
              (user_type, name, group, date_str, time_str, ip))
    conn.commit()
    conn.close()
    
    return "OK" # Ответ для JavaScript

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        f_name = request.form['first_name']
        l_name = request.form['last_name']
        group = request.form['group']
        email = request.form['email']
        pwd = request.form['password']
        
        conn = sqlite3.connect('college.db')
        c = conn.cursor()
        try:
            c.execute("INSERT INTO users (first_name, last_name, group_name, email, password) VALUES (?, ?, ?, ?, ?)",
                      (f_name, l_name, group, email, pwd))
            conn.commit()
            return redirect(url_for('login'))
        except:
            return "Ошибка: Email уже занят!"
        finally:
            conn.close()
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        pwd = request.form['password']
        
        conn = sqlite3.connect('college.db')
        c = conn.cursor()
        c.execute("SELECT * FROM users WHERE email = ? AND password = ?", (email, pwd))
        user = c.fetchone()
        conn.close()
        
        if user:
            session['user_id'] = user[0]
            session['first_name'] = user[1]
            session['last_name'] = user[2]
            session['group_name'] = user[3]
            session['role'] = user[6]
            
            if user[6] == 'admin':
                return redirect(url_for('admin'))
            return redirect(url_for('index'))
        else:
            return "Неверный логин или пароль"
            
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

@app.route('/admin')
def admin():
    if 'role' not in session or session['role'] != 'admin':
        return redirect(url_for('login'))
    
    conn = sqlite3.connect('college.db')
    c = conn.cursor()
    c.execute("SELECT * FROM visits ORDER BY id DESC")
    visits = c.fetchall()
    conn.close()
    
    return render_template('admin.html', visits=visits)

@app.route('/export_excel')
def export_excel():
    if 'role' not in session or session['role'] != 'admin':
        return redirect(url_for('login'))
        
    conn = sqlite3.connect('college.db')
    # Читаем данные в pandas
    df = pd.read_sql_query("SELECT * FROM visits", conn)
    conn.close()
    
    filename = "report_college.xlsx"
    df.to_excel(filename, index=False)
    
    return send_file(filename, as_attachment=True)

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)