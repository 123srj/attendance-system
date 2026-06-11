# 智慧校园班级考勤管理系统 - Flask应用
# 学号：092223120 姓名：苏润杰

import os
import sqlite3
import uuid
from datetime import datetime, date, timedelta
from functools import wraps

from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify

app = Flask(__name__)
app.secret_key = 'smart_attendance_secret_key_2026'
app.permanent_session_lifetime = timedelta(hours=8)

# ==================== 数据库初始化 ====================
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'attendance.db')

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    # 用户表（学生/教师/管理员）
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        real_name TEXT NOT NULL,
        role TEXT NOT NULL CHECK(role IN ('student', 'teacher', 'admin')),
        class_name TEXT DEFAULT '',
        student_id TEXT UNIQUE DEFAULT '',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')

    # 考勤记录表
    c.execute('''CREATE TABLE IF NOT EXISTS attendance (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id TEXT NOT NULL,
        student_name TEXT NOT NULL,
        class_name TEXT NOT NULL,
        check_date TEXT NOT NULL,
        check_time TEXT NOT NULL,
        status TEXT NOT NULL CHECK(status IN ('正常', '迟到', '早退', '请假', '缺勤')),
        check_method TEXT DEFAULT '二维码签到',
        remark TEXT DEFAULT '',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')

    # 课程表
    c.execute('''CREATE TABLE IF NOT EXISTS courses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        course_name TEXT NOT NULL,
        teacher_name TEXT NOT NULL,
        class_name TEXT NOT NULL,
        start_time TEXT NOT NULL,
        end_time TEXT NOT NULL,
        week_day INTEGER NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')

    # 请假申请表
    c.execute('''CREATE TABLE IF NOT EXISTS leaves (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id TEXT NOT NULL,
        student_name TEXT NOT NULL,
        class_name TEXT NOT NULL,
        start_date TEXT NOT NULL,
        end_date TEXT NOT NULL,
        reason TEXT NOT NULL,
        status TEXT DEFAULT '待审批' CHECK(status IN ('待审批', '已批准', '已拒绝')),
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')

    # 插入默认管理员
    try:
        c.execute('INSERT INTO users (username, password, real_name, role) VALUES (?, ?, ?, ?)',
                  ('admin', 'admin123', '系统管理员', 'admin'))
    except sqlite3.IntegrityError:
        pass

    # 插入测试数据
    try:
        c.execute('INSERT INTO users (username, password, real_name, role, class_name, student_id) VALUES (?, ?, ?, ?, ?, ?)',
                  ('teacher1', '123456', '张老师', 'teacher', '计算机科学2023级1班', 'T001'))
    except sqlite3.IntegrityError:
        pass

    try:
        c.execute('INSERT INTO users (username, password, real_name, role, class_name, student_id) VALUES (?, ?, ?, ?, ?, ?)',
                  ('student1', '123456', '王小明', 'student', '计算机科学2023级1班', '2023001'))
    except sqlite3.IntegrityError:
        pass

    try:
        c.execute('INSERT INTO users (username, password, real_name, role, class_name, student_id) VALUES (?, ?, ?, ?, ?, ?)',
                  ('student2', '123456', '李小红', 'student', '计算机科学2023级1班', '2023002'))
    except sqlite3.IntegrityError:
        pass

    conn.commit()
    conn.close()

# ==================== 辅助函数 ====================
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('请先登录', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session or session.get('role') != 'admin':
            flash('需要管理员权限', 'danger')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def teacher_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session or session.get('role') not in ('teacher', 'admin'):
            flash('需要教师权限', 'danger')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# ==================== 路由：首页 ====================
@app.route('/')
def index():
    return render_template('index.html')

# ==================== 路由：用户认证 ====================
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')

        conn = get_db()
        user = conn.execute('SELECT * FROM users WHERE username = ? AND password = ?',
                          (username, password)).fetchone()
        conn.close()

        if user:
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['real_name'] = user['real_name']
            session['role'] = user['role']
            session['class_name'] = user['class_name']
            session['student_id'] = user['student_id']
            session.permanent = True

            flash(f'欢迎回来，{user["real_name"]}！', 'success')

            if user['role'] == 'admin':
                return redirect(url_for('admin_dashboard'))
            elif user['role'] == 'teacher':
                return redirect(url_for('teacher_dashboard'))
            else:
                return redirect(url_for('student_dashboard'))
        else:
            flash('用户名或密码错误', 'danger')

    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        real_name = request.form.get('real_name')
        role = request.form.get('role', 'student')
        class_name = request.form.get('class_name', '')
        student_id = request.form.get('student_id', '')

        conn = get_db()
        try:
            conn.execute('INSERT INTO users (username, password, real_name, role, class_name, student_id) VALUES (?, ?, ?, ?, ?, ?)',
                        (username, password, real_name, role, class_name, student_id))
            conn.commit()
            flash('注册成功，请登录', 'success')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('用户名已存在', 'danger')
        finally:
            conn.close()

    return render_template('register.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('已退出登录', 'info')
    return redirect(url_for('index'))

# ==================== 路由：学生端 ====================
@app.route('/student/dashboard')
@login_required
def student_dashboard():
    if session.get('role') != 'student':
        flash('无权限访问', 'danger')
        return redirect(url_for('login'))

    conn = get_db()
    today = date.today().isoformat()

    # 今日考勤情况
    today_record = conn.execute('SELECT * FROM attendance WHERE student_id = ? AND check_date = ?',
                               (session['student_id'], today)).fetchone()

    # 本月考勤统计
    month_start = date.today().replace(day=1).isoformat()
    month_records = conn.execute('SELECT * FROM attendance WHERE student_id = ? AND check_date >= ?',
                                (session['student_id'], month_start)).fetchall()

    total = len(month_records)
    normal = sum(1 for r in month_records if r['status'] == '正常')
    late = sum(1 for r in month_records if r['status'] == '迟到')
    leave = sum(1 for r in month_records if r['status'] == '请假')
    absent = sum(1 for r in month_records if r['status'] == '缺勤')

    # 最近的考勤记录
    recent_records = conn.execute(
        'SELECT * FROM attendance WHERE student_id = ? ORDER BY check_date DESC, check_time DESC LIMIT 10',
        (session['student_id'],)).fetchall()

    # 请假记录
    leave_records = conn.execute(
        'SELECT * FROM leaves WHERE student_id = ? ORDER BY created_at DESC LIMIT 5',
        (session['student_id'],)).fetchall()

    conn.close()

    return render_template('student_dashboard.html',
                         today_record=today_record,
                         total=total, normal=normal, late=late, leave=leave, absent=absent,
                         recent_records=recent_records,
                         leave_records=leave_records)

@app.route('/student/checkin', methods=['GET', 'POST'])
@login_required
def student_checkin():
    if session.get('role') != 'student':
        flash('无权限访问', 'danger')
        return redirect(url_for('login'))

    if request.method == 'POST':
        conn = get_db()
        today = date.today().isoformat()
        now = datetime.now().strftime('%H:%M:%S')

        # 检查今日是否已签到
        existing = conn.execute(
            'SELECT * FROM attendance WHERE student_id = ? AND check_date = ?',
            (session['student_id'], today)).fetchone()

        if existing:
            flash('今日已签到，无需重复签到', 'warning')
            conn.close()
            return redirect(url_for('student_dashboard'))

        # 判断是否迟到（9:00之后为迟到）
        status = '正常'
        if now > '09:00:00':
            status = '迟到'

        conn.execute('INSERT INTO attendance (student_id, student_name, class_name, check_date, check_time, status, check_method) VALUES (?, ?, ?, ?, ?, ?, ?)',
                    (session['student_id'], session['real_name'], session['class_name'], today, now, status, '二维码签到'))
        conn.commit()
        conn.close()

        flash(f'签到成功！状态：{status}', 'success')
        return redirect(url_for('student_dashboard'))

    return render_template('student_checkin.html')

@app.route('/student/apply_leave', methods=['GET', 'POST'])
@login_required
def apply_leave():
    if session.get('role') != 'student':
        flash('无权限访问', 'danger')
        return redirect(url_for('login'))

    if request.method == 'POST':
        start_date = request.form.get('start_date')
        end_date = request.form.get('end_date')
        reason = request.form.get('reason')

        conn = get_db()
        conn.execute('INSERT INTO leaves (student_id, student_name, class_name, start_date, end_date, reason) VALUES (?, ?, ?, ?, ?, ?)',
                    (session['student_id'], session['real_name'], session['class_name'], start_date, end_date, reason))
        conn.commit()
        conn.close()

        flash('请假申请已提交，等待审批', 'success')
        return redirect(url_for('student_dashboard'))

    return render_template('apply_leave.html')

# ==================== 路由：教师端 ====================
@app.route('/teacher/dashboard')
@login_required
@teacher_required
def teacher_dashboard():
    conn = get_db()
    today = date.today().isoformat()

    # 今日考勤统计（按班级）
    class_name = session.get('class_name', '')
    if class_name:
        today_records = conn.execute(
            'SELECT * FROM attendance WHERE class_name = ? AND check_date = ? ORDER BY check_time',
            (class_name, today)).fetchall()
        total_students = conn.execute(
            'SELECT COUNT(*) as cnt FROM users WHERE role = ? AND class_name = ?',
            ('student', class_name)).fetchone()['cnt']
    else:
        today_records = conn.execute(
            'SELECT * FROM attendance WHERE check_date = ? ORDER BY check_time',
            (today,)).fetchall()
        total_students = conn.execute(
            'SELECT COUNT(*) as cnt FROM users WHERE role = ?',
            ('student',)).fetchone()['cnt']

    checked_in = len(today_records)

    # 待审批请假
    pending_leaves = conn.execute(
        'SELECT * FROM leaves WHERE status = ? ORDER BY created_at DESC',
        ('待审批',)).fetchall()

    # 按班级获取学生列表及本月考勤
    students = conn.execute(
        'SELECT * FROM users WHERE role = ? ORDER BY class_name, real_name',
        ('student',)).fetchall()

    conn.close()

    return render_template('teacher_dashboard.html',
                         today_records=today_records,
                         checked_in=checked_in,
                         total_students=total_students,
                         pending_leaves=pending_leaves,
                         students=students)

@app.route('/teacher/approve_leave/<int:leave_id>/<action>')
@login_required
@teacher_required
def approve_leave(leave_id, action):
    conn = get_db()
    status = '已批准' if action == 'approve' else '已拒绝'
    conn.execute('UPDATE leaves SET status = ? WHERE id = ?', (status, leave_id))
    conn.commit()
    conn.close()
    flash(f'请假申请已{status}', 'success')
    return redirect(url_for('teacher_dashboard'))

@app.route('/teacher/manual_checkin', methods=['POST'])
@login_required
@teacher_required
def manual_checkin():
    student_id = request.form.get('student_id')
    status = request.form.get('status', '正常')
    remark = request.form.get('remark', '')
    today = date.today().isoformat()
    now = datetime.now().strftime('%H:%M:%S')

    conn = get_db()
    student = conn.execute('SELECT * FROM users WHERE student_id = ? AND role = ?',
                          (student_id, 'student')).fetchone()

    if not student:
        flash('未找到该学生', 'danger')
        conn.close()
        return redirect(url_for('teacher_dashboard'))

    # 检查是否已签到
    existing = conn.execute(
        'SELECT * FROM attendance WHERE student_id = ? AND check_date = ?',
        (student_id, today)).fetchone()

    if existing:
        flash(f'{student["real_name"]} 今日已签到', 'warning')
        conn.close()
        return redirect(url_for('teacher_dashboard'))

    conn.execute('INSERT INTO attendance (student_id, student_name, class_name, check_date, check_time, status, check_method, remark) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                (student_id, student['real_name'], student['class_name'], today, now, status, '教师手动签到', remark))
    conn.commit()
    conn.close()

    flash(f'{student["real_name"]} 签到成功（{status}）', 'success')
    return redirect(url_for('teacher_dashboard'))

@app.route('/teacher/statistics')
@login_required
@teacher_required
def teacher_statistics():
    conn = get_db()
    class_name = session.get('class_name', '')

    # 获取所有学生
    if class_name:
        students = conn.execute(
            'SELECT * FROM users WHERE role = ? AND class_name = ? ORDER BY student_id',
            ('student', class_name)).fetchall()
    else:
        students = conn.execute(
            'SELECT * FROM users WHERE role = ? ORDER BY class_name, student_id',
            ('student',)).fetchall()

    # 获取当前月份
    month = request.args.get('month', date.today().strftime('%Y-%m'))
    month_start = f'{month}-01'
    # 获取下个月的第一天
    year, mon = map(int, month.split('-'))
    if mon == 12:
        next_month = f'{year+1}-01-01'
    else:
        next_month = f'{year}-{mon+1:02d}-01'

    # 每个学生的考勤统计
    student_stats = []
    for s in students:
        records = conn.execute(
            'SELECT * FROM attendance WHERE student_id = ? AND check_date >= ? AND check_date < ?',
            (s['student_id'], month_start, next_month)).fetchall()

        total = len(records)
        normal = sum(1 for r in records if r['status'] == '正常')
        late = sum(1 for r in records if r['status'] == '迟到')
        absent = sum(1 for r in records if r['status'] == '缺勤')
        leave = sum(1 for r in records if r['status'] == '请假')
        attendance_rate = round((normal + late) / max(total, 1) * 100, 1)

        student_stats.append({
            'student_id': s['student_id'],
            'name': s['real_name'],
            'class_name': s['class_name'],
            'total': total,
            'normal': normal,
            'late': late,
            'absent': absent,
            'leave': leave,
            'attendance_rate': attendance_rate
        })

    conn.close()
    return render_template('teacher_statistics.html', student_stats=student_stats, month=month)

# ==================== 路由：管理员端 ====================
@app.route('/admin/dashboard')
@login_required
@admin_required
def admin_dashboard():
    conn = get_db()

    total_users = conn.execute('SELECT COUNT(*) as cnt FROM users').fetchone()['cnt']
    total_students = conn.execute('SELECT COUNT(*) as cnt FROM users WHERE role = ?', ('student',)).fetchone()['cnt']
    total_teachers = conn.execute('SELECT COUNT(*) as cnt FROM users WHERE role = ?', ('teacher',)).fetchone()['cnt']
    total_records = conn.execute('SELECT COUNT(*) as cnt FROM attendance').fetchone()['cnt']
    today_records = conn.execute('SELECT COUNT(*) as cnt FROM attendance WHERE check_date = ?',
                                (date.today().isoformat(),)).fetchone()['cnt']

    conn.close()

    return render_template('admin_dashboard.html',
                         total_users=total_users,
                         total_students=total_students,
                         total_teachers=total_teachers,
                         total_records=total_records,
                         today_records=today_records)

@app.route('/admin/users')
@login_required
@admin_required
def admin_users():
    conn = get_db()
    users = conn.execute('SELECT * FROM users ORDER BY role, class_name, real_name').fetchall()
    conn.close()
    return render_template('admin_users.html', users=users)

@app.route('/admin/delete_user/<int:user_id>')
@login_required
@admin_required
def delete_user(user_id):
    conn = get_db()
    conn.execute('DELETE FROM users WHERE id = ?', (user_id,))
    conn.commit()
    conn.close()
    flash('用户已删除', 'success')
    return redirect(url_for('admin_users'))

@app.route('/admin/reset_password/<int:user_id>')
@login_required
@admin_required
def reset_password(user_id):
    conn = get_db()
    conn.execute('UPDATE users SET password = ? WHERE id = ?', ('123456', user_id))
    conn.commit()
    conn.close()
    flash('密码已重置为 123456', 'success')
    return redirect(url_for('admin_users'))

@app.route('/admin/all_attendance')
@login_required
@admin_required
def admin_all_attendance():
    conn = get_db()
    date_filter = request.args.get('date', date.today().isoformat())
    records = conn.execute(
        'SELECT * FROM attendance WHERE check_date = ? ORDER BY check_time',
        (date_filter,)).fetchall()
    conn.close()
    return render_template('admin_attendance.html', records=records, date_filter=date_filter)

# ==================== 路由：API（给二维码签到用） ====================
@app.route('/api/checkin_qr')
def checkin_qr():
    """扫码签到页面"""
    return render_template('qr_checkin.html')

@app.route('/api/process_qr', methods=['POST'])
def process_qr():
    """处理二维码签到"""
    student_id = request.form.get('student_id')
    password = request.form.get('password')

    conn = get_db()
    student = conn.execute('SELECT * FROM users WHERE student_id = ? AND role = ?',
                          (student_id, 'student')).fetchone()

    if not student:
        conn.close()
        return jsonify({'success': False, 'message': '未找到该学生'})

    # 验证身份（使用密码验证）
    user = conn.execute('SELECT * FROM users WHERE student_id = ? AND password = ?',
                       (student_id, password)).fetchone()

    if not user:
        conn.close()
        return jsonify({'success': False, 'message': '密码错误，身份验证失败'})

    today = date.today().isoformat()
    now = datetime.now().strftime('%H:%M:%S')

    existing = conn.execute('SELECT * FROM attendance WHERE student_id = ? AND check_date = ?',
                           (student_id, today)).fetchone()

    if existing:
        conn.close()
        return jsonify({'success': False, 'message': f'{student["real_name"]} 今日已签到（{existing["status"]}）'})

    status = '正常'
    if now > '09:00:00':
        status = '迟到'

    conn.execute('INSERT INTO attendance (student_id, student_name, class_name, check_date, check_time, status, check_method) VALUES (?, ?, ?, ?, ?, ?, ?)',
                (student_id, student['real_name'], student['class_name'], today, now, status, '二维码扫码签到'))
    conn.commit()
    conn.close()

    return jsonify({'success': True, 'message': f'{student["real_name"]} 签到成功！状态：{status}'})

# ==================== 初始化并运行 ====================
if __name__ == '__main__':
    init_db()
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)
