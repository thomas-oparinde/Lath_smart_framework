"""
database.py
-----------------------------------
Handles SQLite3 database creation and connection
for the Smart University Collaboration Framework.
"""

import os
import sqlite3
from sqlite3 import Error

DB_NAME = "smart_university.db"
UPLOAD_DIR = "uploads"


def create_connection():
    """
    Create and return a database connection.
    """
    connection = None

    try:
        connection = sqlite3.connect(DB_NAME)
        print("Database connected successfully.")
    except Error as error:
        print(f"Database connection error: {error}")

    return connection


def create_tables():
    """
    Create all necessary tables.
    """
    connection = create_connection()
    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT UNIQUE NOT NULL,
            full_name TEXT NOT NULL,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            user_id TEXT NOT NULL,
            hall_name TEXT NOT NULL,
            booking_date TEXT NOT NULL,
            booking_time TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sender_username TEXT NOT NULL,
            sender_user_id TEXT NOT NULL,
            receiver_username TEXT NOT NULL,
            encrypted_message TEXT,
            file_path TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    connection.commit()
    connection.close()

    print("All tables created successfully.")


def init_db():
    """Initialize the database and upload directory for the app."""
    create_tables()
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    print(f"Database initialized and {UPLOAD_DIR} directory verified.")
