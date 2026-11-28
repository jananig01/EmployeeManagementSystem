import os
import re
import logging
from pathlib import Path
from logging.handlers import RotatingFileHandler
from datetime import date, timedelta
from decimal import Decimal
from contextlib import closing

from flask import (Flask, render_template, request, redirect, url_for,
                   flash, session, g, jsonify)
from flask_wtf.csrf import CSRFProtect, CSRFError
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.exceptions import HTTPException
from mysql.connector import IntegrityError, Error
from dotenv import load_dotenv
from db import get_db_connection
from employee_api import employee_api

load_dotenv()
app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ['SECRET_KEY']
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=1)
app.config['MAX_CONTENT_LENGTH'] = 1_000_000
# Initialize CSRF after registering the authorization hook below.
csrf = CSRFProtect()
app.register_blueprint(employee_api)

# APPLICATION LOGGING
log_directory = Path(__file__).resolve().parent / 'logs'
log_directory.mkdir(exist_ok=True)
file_handler = RotatingFileHandler(log_directory / 'app.log',
    maxBytes=1_000_000, backupCount=3, encoding='utf-8')
file_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
file_handler.setLevel(logging.INFO)
app.logger.setLevel(logging.INFO)
app.logger.addHandler(file_handler)
app.logger.info('Employee Management System started')

# COMMON ERROR HANDLING
ERROR_MESSAGES = {
    400: ('Bad Request', 'The request could not be processed.'),
    401: ('Authentication Required', 'Please log in to continue.'),
    403: ('Access Denied', 'You do not have permission to access this page.'),
    404: ('Page Not Found', 'The requested page does not exist.'),
    405: ('Method Not Allowed', 'This request method is not supported.'),
    413: ('Request Too Large', 'The request exceeds the allowed size.'),
    415: ('Unsupported Media Type', 'The request content type is not supported.'),
    500: ('Internal Server Error', 'Something went wrong. Please try again later.'),
    503: ('Service Unavailable', 'The service is temporarily unavailable. Please try again later.')
}


def is_api_request():
    return request.path == '/api' or request.path.startswith('/api/')


def render_error_page(code):
    title, message = ERROR_MESSAGES.get(code, ('Request Error', 'Unable to process your request.'))
    if is_api_request():
        return jsonify(success=False, message=message), code
    return render_template('error.html', error_code=code,
                           error_title=title, error_message=message), code


@app.errorhandler(HTTPException)
def handle_http_error(error):
    app.logger.warning('HTTP error: %s', error.code)
    # Preserve HTTP headers, especially Allow on a 405 response.
    response = error.get_response()
    if is_api_request():
        _, message = ERROR_MESSAGES.get(error.code, ('Request Error', 'Unable to process your request.'))
        response.set_data(app.json.dumps({'success': False, 'message': message}))
        response.content_type = 'application/json'
    else:
        html, _ = render_error_page(error.code)
        response.set_data(html)
        response.content_type = 'text/html; charset=utf-8'
    return response


@app.errorhandler(CSRFError)
def handle_csrf_error(error):
    app.logger.warning('CSRF validation failed')
    message = 'Your security token is missing, invalid or expired. Obtain a fresh token and try again.'
    if is_api_request():
        return jsonify(success=False, message=message), 400
    return render_template('error.html', error_code=400,
        error_title='Invalid or Expired Request', error_message=message), 400


@app.errorhandler(Error)
def handle_database_error(error):
    app.logger.error('Database error: %s, error code: %s', type(error).__name__, error.errno)
    connection_errors = {1040, 1203, 2002, 2003, 2005, 2006, 2013, 2055}
    return render_error_page(503 if error.errno in connection_errors else 500)


@app.errorhandler(Exception)
def handle_unexpected_error(error):
    if isinstance(error, HTTPException):
        return handle_http_error(error)
    app.logger.error('Unexpected application error: %s', type(error).__name__)
    return render_error_page(500)


@app.after_request
def prevent_sensitive_cache(response):
    if request.endpoint != 'static':
        response.headers['Cache-Control'] = 'no-store'
    return response


# AUTHENTICATION AND AUTHORIZATION
@app.before_request
def protect_routes():
    if request.endpoint in ('login', 'static', None):
        return
    user_id = session.get('user_id')
    if not user_id:
        if is_api_request():
            return jsonify(success=False, message='Authentication required'), 401
        flash('Please log in to continue.', 'warning')
        return redirect(url_for('login'))
    with closing(get_db_connection()) as connection:
        with closing(connection.cursor(dictionary=True, buffered=True)) as cursor:
            cursor.execute('SELECT id, username, role FROM users WHERE id = %s', (user_id,))
            user = cursor.fetchone()
    if not user or user['role'] != 'admin':
        session.clear()
        app.logger.warning('Unauthorized access rejected')
        if is_api_request():
            if not user:
                return jsonify(success=False, message='Authentication required'), 401
            return jsonify(success=False, message='Access denied'), 403
        flash('You are not authorized to access this page.', 'danger')
        return redirect(url_for('login'))
    g.current_user = user


# Auth hook runs first; CSRF remains enabled for all state-changing routes.
csrf.init_app(app)


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        if not username or not password:
            flash('Username and password are required.', 'danger')
            return render_template('login.html')
        if len(username) > 50 or len(password) > 1024:
            flash('Invalid username or password.', 'danger')
            return render_template('login.html')
        with closing(get_db_connection()) as connection:
            with closing(connection.cursor(dictionary=True, buffered=True)) as cursor:
                cursor.execute('SELECT id, username, password_hash, role FROM users WHERE username = %s', (username,))
                user = cursor.fetchone()
        if user and check_password_hash(user['password_hash'], password) and user['role'] == 'admin':
            session.clear()
            session['user_id'] = user['id']
            session.permanent = True
            app.logger.info('Administrator login successful')
            flash(f"Welcome, {user['username']}!", 'success')
            return redirect(url_for('home'))
        app.logger.warning('Login attempt failed')
        flash('Invalid username or password.', 'danger')
    return render_template('login.html')


@app.post('/logout')
def logout():
    session.clear()
    app.logger.info('Administrator logged out')
    flash('Logged out successfully.', 'success')
    return redirect(url_for('login'))


# USER ACCOUNT MANAGEMENT
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        role = request.form.get('role', 'staff').strip()
        if not all([username, email, password, confirm_password, role]):
            flash('All fields are required.', 'danger')
            return render_template('register.html')
        if not re.fullmatch(r'[A-Za-z0-9_]{3,50}', username):
            flash('Username must contain 3-50 letters, numbers or underscores.', 'danger')
            return render_template('register.html')
        if len(email) > 150 or not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email):
            flash('Enter a valid email address.', 'danger')
            return render_template('register.html')
        if not 12 <= len(password) <= 128:
            flash('Password must contain 12-128 characters.', 'danger')
            return render_template('register.html')
        if password != confirm_password:
            flash('Passwords do not match.', 'danger')
            return render_template('register.html')
        if role not in ('admin', 'staff'):
            flash('Invalid user role.', 'danger')
            return render_template('register.html')
        password_hash = generate_password_hash(password)
        with closing(get_db_connection()) as connection:
            with closing(connection.cursor()) as cursor:
                try:
                    cursor.execute('''INSERT INTO users (username, email, password_hash, role)
                                      VALUES (%s, %s, %s, %s)''', (username, email, password_hash, role))
                    connection.commit()
                except IntegrityError as error:
                    connection.rollback()
                    if error.errno == 1062:
                        flash('Username or email already exists.', 'danger')
                        return render_template('register.html')
                    raise
        app.logger.info('New user account created')
        flash('User account created successfully!', 'success')
        return redirect(url_for('view_users'))
    return render_template('register.html')


@app.get('/users')
def view_users():
    with closing(get_db_connection()) as connection:
        with closing(connection.cursor(dictionary=True, buffered=True)) as cursor:
            cursor.execute('SELECT id, username, email, role, created_at FROM users ORDER BY id DESC')
            users = cursor.fetchall()
    return render_template('users.html', users=users, total_users=len(users),
        admin_count=sum(1 for user in users if user['role'] == 'admin'),
        staff_count=sum(1 for user in users if user['role'] == 'staff'))


@app.post('/users/delete/<int:id>')
def delete_user(id):
    if id == g.current_user['id']:
        flash('You cannot delete your own account.', 'danger')
        return redirect(url_for('view_users'))
    with closing(get_db_connection()) as connection:
        with closing(connection.cursor()) as cursor:
            try:
                cursor.execute("DELETE FROM users WHERE id = %s AND role = 'staff'", (id,))
                deleted_rows = cursor.rowcount
                connection.commit()
                if deleted_rows > 0:
                    app.logger.info('Staff account deleted: ID %s', id)
                    flash('User account deleted successfully!', 'success')
                else:
                    flash('User not found or account is protected.', 'warning')
            except IntegrityError:
                connection.rollback()
                flash('Unable to delete this user account.', 'danger')
    return redirect(url_for('view_users'))


# EMPLOYEE FORM VALIDATION
def validate_employee_form():
    name = request.form.get('name', '').strip()
    email = request.form.get('email', '').strip()
    phone = request.form.get('phone', '').strip()
    department = request.form.get('department', '').strip()
    designation = request.form.get('designation', '').strip()
    salary = request.form.get('salary', '').strip()
    joining_date = request.form.get('joining_date', '').strip()
    if not all([name, email, phone, department, designation, salary, joining_date]):
        flash('All fields are required.', 'danger')
        return None
    if len(name) > 100 or len(email) > 150 or len(phone) > 15 or len(department) > 100 or len(designation) > 100:
        flash('Input exceeds allowed length.', 'danger')
        return None
    if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email):
        flash('Enter a valid email address.', 'danger')
        return None
    if not re.fullmatch(r'\+?[0-9]{7,15}', phone):
        flash('Enter a valid phone number.', 'danger')
        return None
    try:
        if not re.fullmatch(r'[0-9]{1,8}(\.[0-9]{1,2})?', salary):
            raise ValueError('Invalid salary')
        salary = Decimal(salary)
        joining_date = date.fromisoformat(joining_date)
        if joining_date.year < 1000:
            raise ValueError('Invalid date')
    except ValueError:
        flash('Enter a valid salary and date.', 'danger')
        return None
    return (name, email, phone, department, designation, salary, joining_date)


# DASHBOARD
@app.get('/')
def home():
    with closing(get_db_connection()) as connection:
        with closing(connection.cursor(dictionary=True, buffered=True)) as cursor:
            cursor.execute('''SELECT COUNT(*) AS total_employees,
                COUNT(DISTINCT department) AS total_departments,
                COALESCE(AVG(salary), 0) AS average_salary FROM employees''')
            stats = cursor.fetchone()
            cursor.execute('SELECT id, name, department, salary FROM employees ORDER BY id DESC LIMIT 5')
            employees = cursor.fetchall()
    return render_template('index.html', total_employees=stats['total_employees'],
        total_departments=stats['total_departments'], average_salary=stats['average_salary'], employees=employees)


# CREATE EMPLOYEE (HTML)
@app.route('/add', methods=['GET', 'POST'])
def add_employee():
    if request.method == 'POST':
        values = validate_employee_form()
        if values is None:
            return render_template('add.html')
        with closing(get_db_connection()) as connection:
            with closing(connection.cursor()) as cursor:
                try:
                    cursor.execute('''INSERT INTO employees
                        (name, email, phone, department, designation, salary, joining_date)
                        VALUES (%s, %s, %s, %s, %s, %s, %s)''', values)
                    connection.commit()
                except IntegrityError as error:
                    connection.rollback()
                    if error.errno == 1062:
                        flash('Email already exists.', 'danger')
                        return render_template('add.html')
                    raise
        app.logger.info('New employee added')
        flash('Employee added successfully!', 'success')
        return redirect(url_for('home'))
    return render_template('add.html')


# VIEW EMPLOYEES AND SEARCH/FILTER (HTML)
@app.get('/employees')
def view_employees():
    search = request.args.get('search', '').strip()
    department = request.args.get('department', '').strip()
    with closing(get_db_connection()) as connection:
        with closing(connection.cursor(dictionary=True, buffered=True)) as cursor:
            cursor.execute('SELECT DISTINCT department FROM employees ORDER BY department ASC')
            departments = cursor.fetchall()
            query = '''SELECT id, name, email, phone, department, designation,
                              salary, joining_date FROM employees WHERE 1 = 1'''
            params = []
            if search:
                escaped_search = search.replace('!', '!!').replace('%', '!%').replace('_', '!_')
                search_value = f'%{escaped_search}%'
                query += """ AND (name LIKE %s ESCAPE '!' OR email LIKE %s ESCAPE '!'
                             OR designation LIKE %s ESCAPE '!')"""
                params.extend([search_value, search_value, search_value])
            if department:
                query += ' AND department = %s'
                params.append(department)
            query += ' ORDER BY id DESC'
            cursor.execute(query, tuple(params))
            employees = cursor.fetchall()
    return render_template('employees.html', employees=employees, departments=departments,
                           search=search, selected_department=department)


# UPDATE EMPLOYEE (HTML)
@app.route('/edit/<int:id>', methods=['GET', 'POST'])
def edit_employee(id):
    with closing(get_db_connection()) as connection:
        with closing(connection.cursor(dictionary=True, buffered=True)) as cursor:
            cursor.execute('''SELECT id, name, email, phone, department, designation,
                              salary, joining_date FROM employees WHERE id = %s''', (id,))
            employee = cursor.fetchone()
            if employee is None:
                flash('Employee not found.', 'danger')
                return redirect(url_for('view_employees'))
            if request.method == 'POST':
                values = validate_employee_form()
                if values is None:
                    return render_template('edit.html', employee=employee)
                try:
                    cursor.execute('''UPDATE employees SET name = %s, email = %s,
                        phone = %s, department = %s, designation = %s, salary = %s,
                        joining_date = %s WHERE id = %s''', values + (id,))
                    connection.commit()
                except IntegrityError as error:
                    connection.rollback()
                    if error.errno == 1062:
                        flash('Email already exists.', 'danger')
                        return render_template('edit.html', employee=employee)
                    raise
                app.logger.info('Employee updated: ID %s', id)
                flash('Employee updated successfully!', 'success')
                return redirect(url_for('view_employees'))
    return render_template('edit.html', employee=employee)


# DELETE EMPLOYEE (HTML)
@app.post('/delete/<int:id>')
def delete_employee(id):
    with closing(get_db_connection()) as connection:
        with closing(connection.cursor()) as cursor:
            try:
                cursor.execute('DELETE FROM employees WHERE id = %s', (id,))
                deleted_rows = cursor.rowcount
                connection.commit()
                if deleted_rows > 0:
                    app.logger.info('Employee deleted: ID %s', id)
                    flash('Employee deleted successfully!', 'success')
                else:
                    flash('Employee not found.', 'warning')
            except IntegrityError:
                connection.rollback()
                flash('Unable to delete this employee.', 'danger')
    return redirect(url_for('view_employees'))


if __name__ == '__main__':
    app.run(debug=False)
