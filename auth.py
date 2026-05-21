"""
auth.py
-----------------------------------
Handles:
- User registration
- User login
"""

import sqlite3
from validation import (
    validate_student_id,
    validate_staff_id,
    validate_password,
    generate_username
)

DB_NAME = "smart_university.db"


def register_user(user_id, full_name, password, role):
    """
    Register new users into the database.
    """
    connection = sqlite3.connect(DB_NAME)
    cursor = connection.cursor()

    if role.lower() == "student":
        if not validate_student_id(user_id):
            return "Invalid Student ID."
    elif role.lower() == "lecturer":
        if not validate_staff_id(user_id):
            return "Invalid Staff ID."

    if not validate_password(password):
        return "Password must contain letters and numbers and be at least 8 characters."

    username = generate_username(full_name)

    if username == "INVALID_NAME":
        return "Enter full name (First Middle Surname)."

    try:
        cursor.execute("""
            INSERT INTO users (
                user_id,
                full_name,
                username,
                password,
                role
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            user_id,
            full_name,
            username,
            password,
            role
        ))

        connection.commit()

        return f"Registration successful. Generated Username: {username}"
    except sqlite3.IntegrityError:
        return "User already exists."
    finally:
        connection.close()


def login_user(username, password):
    """
    Authenticate users.
    """
    connection = sqlite3.connect(DB_NAME)
    cursor = connection.cursor()

    cursor.execute("""
        SELECT * FROM users
        WHERE username=? AND password=?
    """, (username, password))

    user = cursor.fetchone()
    connection.close()

    if user:
        return f"Welcome {username}"
    return "Invalid login credentials."
