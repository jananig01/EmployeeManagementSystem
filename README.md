
# Employee Management System

A full-stack Employee Management System developed using
Python, Flask and MySQL. The application provides secure
employee record management, administrator authentication,
user account management and RESTful API services.

## Features

- Interactive dashboard with employee statistics
- Employee CRUD operations
- Employee search and department filtering
- Administrator login and logout
- Session-based authentication
- Role-based authorization
- Password hashing using Werkzeug
- User registration and account management
- Administrator account deletion protection
- Server-side input validation
- CSRF protection
- Parameterized SQL queries
- Custom HTTP error pages
- Database exception handling
- Application logging with log rotation
- RESTful API with JSON responses
- Responsive Bootstrap user interface
- Automated integration testing

## Technology Stack

| Technology | Purpose |
|------------|---------|
| Python | Backend programming |
| Flask | Web framework |
| MySQL | Relational database |
| MySQL Connector | Database connectivity |
| HTML5 | Frontend structure |
| CSS3 | Custom styling |
| Bootstrap 5 | Responsive UI |
| Bootstrap Icons | Interface icons |
| Jinja2 | Template rendering |
| Flask-WTF | CSRF protection |
| Werkzeug | Password hashing |
| Python-dotenv | Environment configuration |
| Git | Version control |

## Project Structure

```text
EmployeeManagementSystem/
│
├── static/
│   └── css/
│       ├── style.css
│       ├── login.css
│       └── error.css
│
├── templates/
│   ├── base.html
│   ├── index.html
│   ├── add.html
│   ├── edit.html
│   ├── employees.html
│   ├── login.html
│   ├── register.html
│   ├── users.html
│   └── error.html
│
├── app.py
├── db.py
├── employee_api.py
├── create_admin.py
├── test_app.py
├── schema.sql
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

## Prerequisites

- Python 3.13 or a compatible Python version
- MySQL Server 8.0
- Git
- MySQL Workbench (optional)
- Visual Studio Code (optional)

## Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/jananig01/EmployeeManagementSystem.gitcd EmployeeManagementSystem
```

Replace `<repository-url>` with the actual GitHub
repository URL.

### 2. Create a virtual environment

```bash
python -m venv venv
```

Activate the virtual environment on Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 4. Configure the database

Open `schema.sql` in MySQL Workbench and execute it
to create the database and required tables.

### 5. Configure environment variables

Copy the example environment configuration:

```powershell
Copy-Item .env.example .env
```

Update the `.env` file with your local MySQL credentials.

Generate a secure secret key:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Set the generated value as `SECRET_KEY` in `.env`.

Never commit the actual `.env` file to GitHub.

### 6. Create an administrator account

```bash
python create_admin.py
```

Enter and confirm a strong administrator password
when prompted.

### 7. Run the application

```bash
python app.py
```

Open the following URL in your browser:

http://127.0.0.1:5000/

Log in using the administrator account created
during setup.

## REST API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /api/employees | Retrieve all employees |
| GET | /api/employees/{id} | Retrieve one employee |
| POST | /api/employees | Create an employee |
| PUT | /api/employees/{id} | Update an employee |
| DELETE | /api/employees/{id} | Delete an employee |
| GET | /api/csrf-token | Retrieve CSRF token |

API endpoints require an authenticated administrator
session.

POST, PUT and DELETE requests also require a valid
CSRF token in the X-CSRFToken header.

Salary values can be submitted as decimal strings
to preserve monetary precision.

## Sample API Request

POST /api/employees

```json
{
    "name": "Sample Employee",
    "email": "sample@example.com",
    "phone": "9000000001",
    "department": "IT",
    "designation": "Python Developer",
    "salary": "40000.00",
    "joining_date": "2026-11-28"
}
```

## HTTP Status Codes

- 200: Successful request
- 201: Resource created
- 400: Invalid request
- 401: Authentication required
- 403: Access denied
- 404: Resource not found
- 405: Method not allowed
- 409: Resource conflict
- 413: Request too large
- 415: Unsupported media type
- 500: Internal server error
- 503: Service unavailable

## Database Design

The application uses two MySQL tables:

### Employees

Stores employee information including name, email,
phone number, department, designation, salary
and joining date.

### Users

Stores application usernames, email addresses,
password hashes and assigned roles.

Administrator accounts can manage employee records
and user accounts. Staff accounts are currently
reserved for future role-based functionality.

## Testing

The project includes an automated integration
testing script using Flask's built-in test client.

Run the tests:

```bash
python test_app.py
```

Use a local practice database. The test program creates
temporary employee data and attempts to remove it
after testing.

### Verified Test Result

45 automated checks passed during local development.

Tests cover authentication, REST API operations,
input validation, error handling and temporary
test data cleanup.

## Security Features

- Salted password hashing
- Session-based authentication
- Administrator-only protected routes
- CSRF protection
- Parameterized SQL queries
- Server-side validation
- Environment-based configuration
- Sensitive response cache protection
- Restricted account deletion

## Future Enhancements

- Staff login and restricted permissions
- Employee attendance management
- Leave management
- Department management
- Employee report export
- Password reset and account recovery
- Audit logging
- Production deployment and security hardening

## Project Purpose

This project demonstrates practical full-stack
development using Python, Flask, MySQL, REST APIs,
authentication, database management and automated
application testing.

## Deployment Note

The included Flask development server is intended
for local development. Production deployment requires
a production WSGI server, HTTPS, secure configuration,
login rate limiting and additional security review.


## Application Screenshots

### Login Page
![Login Page](screenshots/login.png)

### Dashboard
![Dashboard](screenshots/dashboard.png)

### Employee List
![Employee List](screenshots/employees.png)

### Add Employee
![Add Employee](screenshots/add-employee.png)

### Edit Employee
![Edit Employee](screenshots/edit-employee.png)

### Create User Account
![Create User](screenshots/create-user.png)
