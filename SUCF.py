"""
app.py
-----------------------------------
Main Gradio Application
"""

import gradio as gr

from database import create_tables
from auth import register_user, login_user
from booking import (
    GENERAL_HALLS,
    LECTURER_ONLY_HALLS,
    book_hall
)
from messaging import send_message

# Create DB tables
create_tables()

ALL_HALLS = GENERAL_HALLS + LECTURER_ONLY_HALLS

# ---------------- SIGN UP FUNCTION ---------------- #

def signup(user_id, full_name, password, role):
    return register_user(
        user_id,
        full_name,
        password,
        role
    )


# ---------------- LOGIN FUNCTION ---------------- #

def login(username, password):
    return login_user(username, password)


# ---------------- BOOK HALL FUNCTION ---------------- #

def book(username, user_id, role,
         hall_name, booking_date, booking_time):

    return book_hall(
        username,
        user_id,
        role,
        hall_name,
        booking_date,
        booking_time
    )


# ---------------- SEND MESSAGE FUNCTION ---------------- #

def message(sender_username,
            sender_user_id,
            receiver_username,
            text_message,
            uploaded_file):

    return send_message(
        sender_username,
        sender_user_id,
        receiver_username,
        text_message,
        uploaded_file
    )


# ---------------- GRADIO UI ---------------- #

with gr.Blocks(title="LAUTECH Smart Collaboration Framework") as app:

    gr.Markdown("""
    # LAUTECH Smart University Collaboration Framework
    """)

    # ---------------- AUTH SECTION ---------------- #

    with gr.Tab("Authentication"):

        with gr.Row():

            with gr.Column():

                gr.Markdown("## Sign Up")

                signup_user_id = gr.Textbox(
                    label="Matric/Staff ID"
                )

                signup_name = gr.Textbox(
                    label="Full Name"
                )

                signup_password = gr.Textbox(
                    label="Password",
                    type="password"
                )

                signup_role = gr.Dropdown(
                    ["Student", "Lecturer"],
                    label="Role"
                )

                signup_output = gr.Textbox(
                    label="Output"
                )

                signup_button = gr.Button("Register")

                signup_button.click(
                    signup,
                    inputs=[
                        signup_user_id,
                        signup_name,
                        signup_password,
                        signup_role
                    ],
                    outputs=signup_output
                )

            # ---------------- LOGIN ---------------- #

            with gr.Column():

                gr.Markdown("## Login")

                login_username = gr.Textbox(
                    label="Username"
                )

                login_password = gr.Textbox(
                    label="Password",
                    type="password"
                )

                login_output = gr.Textbox(
                    label="Output"
                )

                login_button = gr.Button("Login")

                login_button.click(
                    login,
                    inputs=[
                        login_username,
                        login_password
                    ],
                    outputs=login_output
                )

    # ---------------- BOOKING SECTION ---------------- #

    with gr.Tab("Lecture Hall Booking"):

        booking_username = gr.Textbox(
            label="Username"
        )

        booking_user_id = gr.Textbox(
            label="User ID"
        )

        booking_role = gr.Dropdown(
            ["Student", "Lecturer"],
            label="Role"
        )

        hall_name = gr.Dropdown(
            ALL_HALLS,
            label="Hall Name"
        )

        booking_date = gr.Textbox(
            label="Booking Date"
        )

        booking_time = gr.Textbox(
            label="Booking Time"
        )

        booking_output = gr.Textbox(
            label="Booking Status"
        )

        booking_button = gr.Button("Book Hall")

        booking_button.click(
            book,
            inputs=[
                booking_username,
                booking_user_id,
                booking_role,
                hall_name,
                booking_date,
                booking_time
            ],
            outputs=booking_output
        )

    # ---------------- MESSAGING SECTION ---------------- #

    with gr.Tab("Secure Messaging"):

        sender_username = gr.Textbox(
            label="Sender Username"
        )

        sender_user_id = gr.Textbox(
            label="Sender User ID"
        )

        receiver_username = gr.Textbox(
            label="Receiver Username"
        )

        text_message = gr.Textbox(
            label="Message"
        )

        uploaded_file = gr.File(
            label="Upload File"
        )

        message_output = gr.Textbox(
            label="Status"
        )

        send_button = gr.Button("Send")

        send_button.click(
            message,
            inputs=[
                sender_username,
                sender_user_id,
                receiver_username,
                text_message,
                uploaded_file
            ],
            outputs=message_output
        )

# ---------------- RUN APP ---------------- #

app.launch(share=True)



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

    # ---------------- VALIDATIONS ---------------- #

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
    else:
        return "Invalid login credentials."



"""
booking.py
-----------------------------------
Handles lecture hall booking.
"""

import sqlite3

DB_NAME = "smart_university.db"

GENERAL_HALLS = [
    "1200 LT",
    "SIFAX LT",
    "MKO LT",
    "250 LT",
    "1000 FAG",
    "1000 FMGS",
    "1500 CHS",
    "FPAS LT"
]

LECTURER_ONLY_HALLS = [
    "THE GREAT HALL",
    "THE HALL",
    "AMPHITHEATRE"
]


def book_hall(username, user_id, role,
              hall_name, booking_date, booking_time):
    """
    Book lecture halls.
    """

    connection = sqlite3.connect(DB_NAME)
    cursor = connection.cursor()

    # ---------------- ACCESS CONTROL ---------------- #

    if hall_name in LECTURER_ONLY_HALLS:
        if role.lower() != "lecturer":
            return "Only lecturers can book this hall."

    # ---------------- DOUBLE BOOKING CHECK ---------------- #

    cursor.execute("""
        SELECT * FROM bookings
        WHERE hall_name=?
        AND booking_date=?
        AND booking_time=?
    """, (
        hall_name,
        booking_date,
        booking_time
    ))

    existing_booking = cursor.fetchone()

    if existing_booking:
        return "Hall already booked for that date/time."

    # ---------------- INSERT BOOKING ---------------- #

    cursor.execute("""
        INSERT INTO bookings (
            username,
            user_id,
            hall_name,
            booking_date,
            booking_time
        )
        VALUES (?, ?, ?, ?, ?)
    """, (
        username,
        user_id,
        hall_name,
        booking_date,
        booking_time
    ))

    connection.commit()
    connection.close()

    return "Hall booked successfully."



"""
database.py
-----------------------------------
Handles SQLite3 database creation and connection
for the Smart University Collaboration Framework.
"""

import sqlite3
from sqlite3 import Error

DB_NAME = "smart_university.db"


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

    # ---------------- USERS TABLE ---------------- #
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

    # ---------------- BOOKINGS TABLE ---------------- #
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

    # ---------------- MESSAGES TABLE ---------------- #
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


if __name__ == "__main__":
    create_tables()



"""
messaging.py
-----------------------------------
Handles:
- Encrypted messages
- File uploads
"""

import os
import sqlite3
from cryptography.fernet import Fernet

DB_NAME = "smart_university.db"

UPLOAD_FOLDER = "uploaded_files"

# Create folder if it doesn't exist
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Encryption key
KEY = Fernet.generate_key()
cipher = Fernet(KEY)


def encrypt_message(message):
    """
    Encrypt text messages.
    """

    encrypted = cipher.encrypt(message.encode())

    return encrypted.decode()


def decrypt_message(encrypted_message):
    """
    Decrypt text messages.
    """

    decrypted = cipher.decrypt(
        encrypted_message.encode()
    )

    return decrypted.decode()


def send_message(sender_username,
                 sender_user_id,
                 receiver_username,
                 message,
                 uploaded_file=None):
    """
    Send encrypted message and files.
    """

    connection = sqlite3.connect(DB_NAME)
    cursor = connection.cursor()

    encrypted_message = encrypt_message(message)

    file_path = None

    # ---------------- FILE HANDLING ---------------- #

    if uploaded_file:
        filename = os.path.basename(uploaded_file)

        file_path = os.path.join(
            UPLOAD_FOLDER,
            filename
        )

        with open(uploaded_file, "rb") as source:
            with open(file_path, "wb") as destination:
                destination.write(source.read())

    # ---------------- STORE MESSAGE ---------------- #

    cursor.execute("""
        INSERT INTO messages (
            sender_username,
            sender_user_id,
            receiver_username,
            encrypted_message,
            file_path
        )
        VALUES (?, ?, ?, ?, ?)
    """, (
        sender_username,
        sender_user_id,
        receiver_username,
        encrypted_message,
        file_path
    ))

    connection.commit()
    connection.close()

    return "Message sent successfully."



"""
validation.py
-----------------------------------
Contains validation functions for:
- Student IDs
- Staff IDs
- Passwords
- Username generation
"""

import re


def validate_student_id(student_id):
    """
    Student ID must:
    - Be exactly 10 digits
    - Start with 2021, 2022, 2023, 2024, or 2025
    """

    pattern = r"^(2021|2022|2023|2024|2025)\d{6}$"

    return bool(re.fullmatch(pattern, student_id))


def validate_staff_id(staff_id):
    """
    Staff ID:
    - Can contain alphanumeric and special characters
    - Maximum of 14 characters
    """

    return len(staff_id) <= 14


def validate_password(password):
    """
    Password:
    - Minimum 8 characters
    - Must contain letters and numbers
    """

    pattern = r"^(?=.*[A-Za-z])(?=.*\d)[A-Za-z\d]{8,}$"

    return bool(re.fullmatch(pattern, password))


def generate_username(full_name):
    """
    Generate username using:
    First letter of First Name +
    First letter of Middle Name +
    Full Surname

    Example:
    John Adam Smith -> JASmith
    """

    names = full_name.strip().split()

    if len(names) < 3:
        return "INVALID_NAME"

    first_name = names[0]
    middle_name = names[1]
    surname = names[-1]

    username = (
        first_name[0].upper() +
        middle_name[0].upper() +
        surname.capitalize()
    )

    return username