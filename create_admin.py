
from getpass import getpass
from contextlib import closing

from werkzeug.security import generate_password_hash
from mysql.connector import IntegrityError, Error
from db import get_db_connection


def create_admin():

    username = "admin"
    email = "admin@example.com"

    # Get password securely
    password = getpass("Enter admin password: ")

    confirm_password = getpass("Confirm admin password: ")

    # Password validation
    if len(password) < 12:

        print("Password must contain at least 12 characters.")
        return

    if password != confirm_password:

        print("Passwords do not match.")
        return

    # Generate password hash
    password_hash = generate_password_hash(password)

    # Database connection
    try:

        with closing(get_db_connection()) as connection:

            with closing(connection.cursor()) as cursor:

                query = """
                    INSERT INTO users
                    (username, email, password_hash, role)
                    VALUES (%s, %s, %s, %s)
                """

                values = (
                    username,
                    email,
                    password_hash,
                    "admin"
                )

                try:

                    cursor.execute(query, values)

                    connection.commit()

                except IntegrityError as error:

                    connection.rollback()

                    if error.errno == 1062:
                        print("Admin username or email already exists.")
                        return

                    raise

        print("Admin account created successfully!")
        print("Username:", username)
        print("Role: admin")

    except Error:
        print("Database error. Check your database configuration.")


if __name__ == "__main__":
    create_admin()
