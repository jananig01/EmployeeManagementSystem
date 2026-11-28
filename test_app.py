"""Local integration smoke test for Employee Management System.
Uses the configured MySQL database. Only creates/updates/deletes a unique test employee.
Run with: python test_app.py
"""
from contextlib import closing
from datetime import date
from getpass import getpass
from html.parser import HTMLParser
from unittest.mock import patch
from uuid import uuid4

from mysql.connector import Error
import app as application
from db import get_db_connection

app = application.app


class TokenParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.token = None

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if tag == 'input' and fields.get('name') == 'csrf_token':
            self.token = fields.get('value')


def form_token(response):
    parser = TokenParser()
    parser.feed(response.get_data(as_text=True))
    if not parser.token:
        raise RuntimeError('CSRF token not found in HTML')
    return parser.token


class Checks:
    def __init__(self):
        self.passed = 0

    def check(self, name, condition):
        if not condition:
            raise RuntimeError(f'FAIL: {name}')
        self.passed += 1
        print(f'PASS: {name}')

    def status(self, name, response, expected, json_expected=False):
        self.check(f'{name} (expected {expected}, got {response.status_code})',
                   response.status_code == expected
                   and (not json_expected or response.is_json))


def run():
    print('Employee Management System - Local integration tests')
    print('This test uses your configured MySQL database and temporary sample data.')
    if input('Run against your local practice database? [y/N]: ').strip().lower() != 'y':
        print('Cancelled.')
        return 0
    username = input('Admin username [admin]: ').strip() or 'admin'
    password = getpass('Admin password: ')
    checks = Checks()
    client = app.test_client()
    suffix = uuid4().hex
    email = f'ems_test_{suffix}@example.com'
    employee = dict(name=f'EMS Test {suffix[:8]}', email=email,
                    phone='9000000006', department='QA',
                    designation='Test Developer', salary='40000.00',
                    joining_date=date.today().isoformat())
    attempted_insert = False
    cleanup_failed = False
    failed = False

    try:
        checks.status('Guest dashboard redirect', client.get('/'), 302)
        checks.status('Guest API blocked', client.get('/api/employees'), 401, True)
        checks.status('Guest registration blocked', client.get('/register'), 302)
        checks.status('Guest user management blocked', client.get('/users'), 302)
        login_page = client.get('/login')
        checks.status('Login page', login_page, 200)
        wrong = client.post('/login', data={'username': username,
            'password': uuid4().hex, 'csrf_token': form_token(login_page)})
        checks.status('Invalid login rejected', wrong, 200)
        checks.status('Invalid login has no API access', client.get('/api/employees'), 401, True)
        login = client.post('/login', data={'username': username,
            'password': password, 'csrf_token': form_token(client.get('/login'))})
        checks.status('Valid admin login', login, 302)
        for url in ('/', '/employees', '/add', '/users', '/register'):
            checks.status(f'Protected page {url}', client.get(url), 200)
        token_response = client.get('/api/csrf-token')
        checks.status('CSRF token endpoint', token_response, 200, True)
        token = token_response.get_json()['csrf_token']
        headers = {'X-CSRFToken': token}
        all_employees = client.get('/api/employees')
        checks.status('GET employees', all_employees, 200, True)
        body = all_employees.get_json()
        checks.check('Employee count matches list', body['count'] == len(body['data']))
        checks.check('Sensitive response not cached', 'no-store' in all_employees.headers.get('Cache-Control', ''))
        attempted_insert = True
        checks.status('Missing CSRF rejected', client.post('/api/employees', json=employee), 400, True)
        checks.status('Wrong content type rejected', client.post('/api/employees', data='hello', headers=headers), 415, True)
        checks.status('Missing fields rejected', client.post('/api/employees', json={}, headers=headers), 400, True)
        checks.status('Negative salary rejected', client.post('/api/employees', json=dict(employee, salary='-1'), headers=headers), 400, True)
        created = client.post('/api/employees', json=employee, headers=headers)
        checks.status('POST creates employee', created, 201, True)
        record = created.get_json()['data']
        employee_id = record['id']
        endpoint = f'/api/employees/{employee_id}'
        checks.check('POST returned our test employee', record['email'] == email)
        checks.check('Location header', created.headers.get('Location') == endpoint)
        checks.status('Duplicate email rejected', client.post('/api/employees', json=employee, headers=headers), 409, True)
        one = client.get(endpoint)
        checks.status('GET single employee', one, 200, True)
        checks.check('GET returns matching record', one.get_json()['data']['email'] == email)
        search = client.get('/employees', query_string={'search': email, 'department': 'QA'})
        checks.status('Website search and filter', search, 200)
        checks.check('Test employee visible in filtered table', employee['name'] in search.get_data(as_text=True))
        checks.status('Website edit page', client.get(f'/edit/{employee_id}'), 200)
        updated = dict(employee, salary='50000.00', designation='Senior Test Developer')
        for name in ('PUT updates employee', 'Repeated PUT succeeds'):
            response = client.put(endpoint, json=updated, headers=headers)
            checks.status(name, response, 200, True)
            checks.check('Updated salary is correct', response.get_json()['data']['salary'] == '50000.00')
        checks.status('DELETE test employee', client.delete(endpoint, headers=headers), 200, True)
        checks.status('Deleted employee not found', client.get(endpoint), 404, True)
        checks.status('Repeated DELETE returns 404', client.delete(endpoint, headers=headers), 404, True)
        checks.status('Unknown API route', client.get('/api/no-such-route'), 404, True)
        checks.status('Unknown website route', client.get('/no-such-route'), 404)
        checks.status('Wrong HTTP method', client.get('/logout'), 405)
        checks.status('Unsupported API method', client.patch(endpoint, json={}, headers=headers), 405, True)
        # Simulate errors, without stopping MySQL or changing its settings.
        with patch.object(application, 'get_db_connection', side_effect=Error(errno=2003)):
            checks.status('Simulated database unavailable', client.get('/api/employees'), 503, True)
        with patch.object(application, 'get_db_connection', side_effect=RuntimeError('Test error')):
            checks.status('Simulated unexpected error', client.get('/api/employees'), 500, True)
        checks.status('Logout', client.post('/logout', data={'csrf_token': token}), 302)
        checks.status('API blocked after logout', client.get('/api/employees'), 401, True)
    except Exception as exc:
        failed = True
        # Avoid printing exception details that might include configuration or personal data.
        print(str(exc) if isinstance(exc, RuntimeError) and str(exc).startswith('FAIL:')
              else f'Test stopped: {type(exc).__name__}. Check the application log.')
    finally:
        if attempted_insert:
            try:
                # Clean up only the unique test email, including after a failed test.
                with closing(get_db_connection()) as connection:
                    with closing(connection.cursor()) as cursor:
                        cursor.execute('DELETE FROM employees WHERE email = %s', (email,))
                        connection.commit()
                print('Temporary test employee cleanup completed.')
            except Exception:
                cleanup_failed = True
                print(f'Cleanup failed. Check and remove only this test email: {email}')
    print(f'\n{checks.passed} checks passed.')
    if failed or cleanup_failed:
        print('TEST RUN FAILED. Fix the issue before continuing.')
        return 1
    print('ALL AUTOMATED CHECKS PASSED.')
    return 0


if __name__ == '__main__':
    raise SystemExit(run())
