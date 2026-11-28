import re
from contextlib import closing
from datetime import date
from decimal import Decimal

from flask import Blueprint, current_app, jsonify, request, url_for
from flask_wtf.csrf import generate_csrf
from mysql.connector import IntegrityError
from db import get_db_connection

employee_api = Blueprint('employee_api', __name__, url_prefix='/api')

FIELDS = ('name', 'email', 'phone', 'department', 'designation',
          'salary', 'joining_date')
EMPLOYEE_SELECT = '''SELECT id, name, email, phone, department,
                            designation, salary, joining_date FROM employees'''


def api_error(message, status):
    return jsonify(success=False, message=message), status


def serialize_employee(employee):
    return {
        'id': employee['id'],
        'name': employee['name'],
        'email': employee['email'],
        'phone': employee['phone'],
        'department': employee['department'],
        'designation': employee['designation'],
        'salary': format(employee['salary'], '.2f'),
        'joining_date': employee['joining_date'].isoformat()
    }


def validate_employee_data(data):
    if not isinstance(data, dict):
        return None, 'A JSON object is required'
    for field in FIELDS:
        if field not in data or data[field] is None:
            return None, f'{field} is required'
    limits = {'name': 100, 'email': 150, 'phone': 15,
              'department': 100, 'designation': 100, 'joining_date': 10}
    cleaned = {}
    for field, limit in limits.items():
        value = data[field]
        if not isinstance(value, str):
            return None, f'{field} must be a string'
        value = value.strip()
        if not value:
            return None, f'{field} is required'
        if len(value) > limit:
            return None, f'{field} exceeds allowed length'
        cleaned[field] = value
    if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', cleaned['email']):
        return None, 'Invalid email address'
    if not re.fullmatch(r'\+?[0-9]{7,15}', cleaned['phone']):
        return None, 'Invalid phone number'
    salary = data['salary']
    if type(salary) not in (str, int):
        return None, 'Salary must be a decimal string or integer'
    salary = str(salary).strip()
    if not re.fullmatch(r'[0-9]{1,8}(\.[0-9]{1,2})?', salary):
        return None, 'Invalid salary'
    cleaned['salary'] = Decimal(salary)
    try:
        value = cleaned['joining_date']
        if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', value):
            raise ValueError
        joining_date = date.fromisoformat(value)
        if joining_date.year < 1000:
            raise ValueError
        cleaned['joining_date'] = joining_date
    except ValueError:
        return None, 'Invalid joining date. Use YYYY-MM-DD'
    return cleaned, None


def read_employee_input():
    if not request.is_json:
        return None, api_error('Content-Type must be application/json', 415)
    cleaned, error = validate_employee_data(request.get_json(silent=True))
    if error:
        return None, api_error(error, 400)
    return tuple(cleaned[field] for field in FIELDS), None


# GET CSRF token for an authenticated API client
@employee_api.get('/csrf-token')
def csrf_token():
    return jsonify(success=True, csrf_token=generate_csrf()), 200


# GET all employees
@employee_api.get('/employees')
def get_employees():
    with closing(get_db_connection()) as connection:
        with closing(connection.cursor(dictionary=True, buffered=True)) as cursor:
            cursor.execute(EMPLOYEE_SELECT + ' ORDER BY id DESC')
            employees = cursor.fetchall()
    data = [serialize_employee(employee) for employee in employees]
    return jsonify(success=True, message='Employees retrieved successfully',
                   count=len(data), data=data), 200


# GET one employee
@employee_api.get('/employees/<int:id>')
def get_employee(id):
    with closing(get_db_connection()) as connection:
        with closing(connection.cursor(dictionary=True, buffered=True)) as cursor:
            cursor.execute(EMPLOYEE_SELECT + ' WHERE id = %s', (id,))
            employee = cursor.fetchone()
    if employee is None:
        return api_error('Employee not found', 404)
    return jsonify(success=True, message='Employee retrieved successfully',
                   data=serialize_employee(employee)), 200


# POST: Create employee
@employee_api.post('/employees')
def create_employee():
    values, failure = read_employee_input()
    if failure is not None:
        return failure
    with closing(get_db_connection()) as connection:
        with closing(connection.cursor(dictionary=True, buffered=True)) as cursor:
            try:
                cursor.execute('''INSERT INTO employees
                    (name, email, phone, department, designation, salary, joining_date)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)''', values)
                employee_id = cursor.lastrowid
                cursor.execute(EMPLOYEE_SELECT + ' WHERE id = %s', (employee_id,))
                employee = cursor.fetchone()
                data = serialize_employee(employee)
                connection.commit()
            except IntegrityError as error:
                connection.rollback()
                if error.errno == 1062:
                    return api_error('Email already exists', 409)
                raise
    current_app.logger.info('Employee created through API: ID %s', employee_id)
    response = jsonify(success=True, message='Employee created successfully', data=data)
    response.status_code = 201
    response.headers['Location'] = url_for('employee_api.get_employee', id=employee_id)
    return response


# PUT: Replace all editable employee fields
@employee_api.put('/employees/<int:id>')
def update_employee(id):
    values, failure = read_employee_input()
    if failure is not None:
        return failure
    with closing(get_db_connection()) as connection:
        with closing(connection.cursor(dictionary=True, buffered=True)) as cursor:
            try:
                # Lock the existing row for the duration of this transaction.
                cursor.execute('SELECT id FROM employees WHERE id = %s FOR UPDATE', (id,))
                if cursor.fetchone() is None:
                    connection.rollback()
                    return api_error('Employee not found', 404)
                cursor.execute('''UPDATE employees SET name = %s, email = %s,
                    phone = %s, department = %s, designation = %s,
                    salary = %s, joining_date = %s WHERE id = %s''', values + (id,))
                cursor.execute(EMPLOYEE_SELECT + ' WHERE id = %s', (id,))
                employee = cursor.fetchone()
                data = serialize_employee(employee)
                connection.commit()
            except IntegrityError as error:
                connection.rollback()
                if error.errno == 1062:
                    return api_error('Email already exists', 409)
                raise
    current_app.logger.info('Employee updated through API: ID %s', id)
    return jsonify(success=True, message='Employee updated successfully', data=data), 200


# DELETE: Remove employee
@employee_api.delete('/employees/<int:id>')
def delete_employee(id):
    with closing(get_db_connection()) as connection:
        with closing(connection.cursor()) as cursor:
            try:
                cursor.execute('DELETE FROM employees WHERE id = %s', (id,))
                if cursor.rowcount == 0:
                    connection.rollback()
                    return api_error('Employee not found', 404)
                connection.commit()
            except IntegrityError as error:
                connection.rollback()
                if error.errno == 1451:
                    return api_error('Employee is referenced by another record', 409)
                raise
    current_app.logger.info('Employee deleted through API: ID %s', id)
    return jsonify(success=True, message='Employee deleted successfully',
                   data={'id': id}), 200
