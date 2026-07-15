import sqlite3
import os

DB_NAME = "lautech_collab.db"
UPLOAD_DIR = "uploads"

def init_db():
    """Initializes the SQLite database and creates necessary tables."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    # Enable foreign keys for SQLite
    cursor.execute("PRAGMA foreign_keys = ON;")

    # 1. Users Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id TEXT PRIMARY KEY,
            full_name TEXT NOT NULL,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL
        )
    ''')

    # 2. Bookings Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            hall_name TEXT NOT NULL,
            booking_date TEXT NOT NULL,
            booking_time TEXT NOT NULL,
            booked_by TEXT NOT NULL,
            FOREIGN KEY(booked_by) REFERENCES users(user_id)
        )
    ''')

    # 3. Messages Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sender_id TEXT NOT NULL,
            sender_username TEXT NOT NULL,
            message_text BLOB, -- Stored as BLOB for encrypted bytes
            file_path TEXT,
            file_name TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(sender_id) REFERENCES users(user_id)
        )
    ''')

    conn.commit()
    conn.close()
    
    # Ensure local directory for file sharing exists
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    print(f"Database initialized and {UPLOAD_DIR} directory verified.")

if __name__ == "__main__":
    init_db()


import sqlite3
import re
import os
import hashlib
import shutil
from cryptography.fernet import Fernet
from database import DB_NAME, UPLOAD_DIR

# --- Encryption Setup ---
# In production, securely store and load this key via environment variables
SECRET_KEY_FILE = "secret.key"
if not os.path.exists(SECRET_KEY_FILE):
    key = Fernet.generate_key()
    with open(SECRET_KEY_FILE, "wb") as key_file:
        key_file.write(key)
else:
    with open(SECRET_KEY_FILE, "rb") as key_file:
        key = key_file.read()

cipher_suite = Fernet(key)

# --- Constants ---
ALLOWED_EXTENSIONS = {'doc', 'docx', 'pdf', 'ppt', 'pptx', 'xlsx'}
GENERAL_HALLS = [
    "1200 LT", "SIFAX LT", "MKO LT", "250 LT", 
    "1000 FAG", "1000 FMGS", "1500 CHS", "FPAS LT"
]
EXCLUSIVE_HALLS = ["THE GREAT HALL", "THE HALL", "AMPHITHEATRE"]

# --- Utility Functions ---
def hash_password(password: str) -> str:
    """Hashes the password using SHA-256 for basic security."""
    return hashlib.sha256(password.encode()).hexdigest()

def generate_username(full_name: str) -> str:
    """
    Generates a username: 1st letter of First Name + 1st letter of Middle Name + Surname.
    Handles users without a middle name gracefully.
    """
    parts = full_name.strip().split()
    if len(parts) >= 3:
        # First Name, Middle Name(s), Surname
        return f"{parts[0][0].upper()}{parts[1][0].upper()}{parts[-1].capitalize()}"
    elif len(parts) == 2:
        # First Name, Surname
        return f"{parts[0][0].upper()}{parts[-1].capitalize()}"
    elif len(parts) == 1:
        return parts[0].capitalize()
    return "UnknownUser"

# --- 1. Authentication & Registration Module ---
def register_user(user_id, full_name, password, role):
    user_id = str(user_id).strip()
    password = str(password).strip()
    
    # Validation: Matric No / Staff ID
    if role == "Student":
        if not re.match(r"^(2021|2022|2023|2024|2025)\d{6}$", user_id):
            return False, "Invalid Student ID. Must be 10 integers starting with 2021-2025."
    elif role == "Lecturer":
        if not (1 <= len(user_id) <= 14) or not re.match(r"^[\w\W]+$", user_id):
            return False, "Invalid Staff ID. Must be up to 14 alphanumeric/special characters."
    else:
        return False, "Invalid Role selected."

    # Validation: Password
    if len(password) < 8 or not password.isalnum():
        return False, "Password must be at least 8 alphanumeric characters."

    username = generate_username(full_name)
    hashed_pw = hash_password(password)

    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO users (user_id, full_name, username, password, role) VALUES (?, ?, ?, ?, ?)",
                       (user_id, full_name, username, hashed_pw, role))
        conn.commit()
        return True, f"Registration successful! Your username is: {username}"
    except sqlite3.IntegrityError:
        return False, "Error: User ID or Username already exists."
    finally:
        conn.close()

def login_user(user_id, password):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT user_id, full_name, username, role FROM users WHERE user_id=? AND password=?", 
                   (user_id, hash_password(password)))
    user = cursor.fetchone()
    conn.close()
    
    if user:
        return True, {"user_id": user[0], "full_name": user[1], "username": user[2], "role": user[3]}
    return False, "Invalid User ID or Password."

# --- 2. Automated Lecture Hall Booking Module ---
def book_lecture_hall(user_data, hall_name, booking_date, booking_time):
    if not user_data:
        return "You must be logged in to book a hall."

    # Access Control Logic
    if hall_name in EXCLUSIVE_HALLS and user_data["role"] != "Lecturer":
        return f"Access Denied: {hall_name} is reserved for Lecturers only."

    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    # Check for Double-Booking
    cursor.execute("SELECT * FROM bookings WHERE hall_name=? AND booking_date=? AND booking_time=?", 
                   (hall_name, booking_date, booking_time))
    if cursor.fetchone():
        conn.close()
        return f"Conflict: {hall_name} is already booked on {booking_date} at {booking_time}."

    # Process Booking
    cursor.execute("INSERT INTO bookings (hall_name, booking_date, booking_time, booked_by) VALUES (?, ?, ?, ?)",
                   (hall_name, booking_date, booking_time, user_data["user_id"]))
    conn.commit()
    conn.close()
    return f"Success: {hall_name} booked for {booking_date} at {booking_time}."

# --- 3. Secure Messaging & File Sharing Module ---
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def send_message_and_file(user_data, message_text, file_obj):
    if not user_data:
        return "You must be logged in to send messages."
    
    encrypted_msg = cipher_suite.encrypt(message_text.encode()) if message_text else b""
    
    saved_file_path = None
    original_filename = None
    
    if file_obj:
        # file_obj in Gradio comes as a file path to a temp directory
        original_filename = os.path.basename(file_obj)
        if not allowed_file(original_filename):
            return "Invalid file type. Allowed: docs, pdfs, ppts, xlsx."
        
        saved_file_path = os.path.join(UPLOAD_DIR, f"{user_data['user_id']}_{original_filename}")
        shutil.copy(file_obj, saved_file_path)

    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO messages (sender_id, sender_username, message_text, file_path, file_name)
        VALUES (?, ?, ?, ?, ?)
    ''', (user_data["user_id"], user_data["username"], encrypted_msg, saved_file_path, original_filename))
    conn.commit()
    conn.close()
    
    return "Message sent securely!"

def fetch_messages():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT sender_id, sender_username, message_text, file_name, timestamp FROM messages ORDER BY timestamp DESC")
    rows = cursor.fetchall()
    conn.close()
    
    chat_display = []
    for row in rows:
        sender_id, sender_username, msg_blob, file_name, timestamp = row
        decrypted_msg = cipher_suite.decrypt(msg_blob).decode() if msg_blob else ""
        
        display_str = f"[{timestamp}] {sender_username} ({sender_id}): {decrypted_msg}"
        if file_name:
            display_str += f" 📎 [Attached File: {file_name}]"
        chat_display.append(display_str)
        
    return "\n".join(chat_display)



import gradio as gr
from database import init_db

# Core logic functions are defined above in this script,
# so no separate core_logic module is required.

# Initialize database on startup
init_db()

ALL_HALLS = GENERAL_HALLS + EXCLUSIVE_HALLS

def process_auth(auth_mode, role, user_id, full_name, password):
    if auth_mode == "Sign Up":
        success, msg = register_user(user_id, full_name, password, role)
        return None, msg if not success else "Registration complete. Please switch to Login."
    else:
        success, result = login_user(user_id, password)
        if success:
            user_data = result
            welcome_msg = f"Welcome {user_data['username']}! ({user_data['role']})"
            return user_data, welcome_msg
        return None, result

def handle_ui_transition(user_state):
    """Toggles visibility of panels based on login state."""
    is_logged_in = user_state is not None
    return (
        gr.update(visible=not is_logged_in), # Auth Panel
        gr.update(visible=is_logged_in),     # Dashboard Panel
    )

def logout():
    return None, "Logged out successfully."

# --- Gradio UI Layout ---
with gr.Blocks(title="LAUTECH Smart Collaboration Framework") as app:
    # State variable to hold the currently logged-in user's data
    current_user = gr.State(None)

    gr.Markdown("# LAUTECH Smart University Collaboration Framework")
    system_message = gr.Markdown("Please Sign Up or Login to continue.")

    # 1. AUTHENTICATION PANEL
    with gr.Column(visible=True) as auth_panel:
        auth_mode = gr.Radio(["Login", "Sign Up"], label="Action", value="Login")
        
        with gr.Row():
            auth_role = gr.Radio(["Student", "Lecturer"], label="Role", value="Student")
            auth_id = gr.Textbox(label="User ID (Matric No / Staff ID)")
            auth_name = gr.Textbox(label="Full Name (Required for Sign Up only)", visible=False)
            auth_pass = gr.Textbox(label="Password", type="password")
            
        auth_btn = gr.Button("Submit", variant="primary")

        # Dynamically show/hide "Full Name" based on action mode
        def toggle_signup_fields(mode):
            return gr.update(visible=mode == "Sign Up")
        auth_mode.change(fn=toggle_signup_fields, inputs=auth_mode, outputs=auth_name)

    # 2. MAIN DASHBOARD (Hidden until login)
    with gr.Column(visible=False) as dashboard_panel:
        logout_btn = gr.Button("Logout", size="sm")
        
        with gr.Tabs():
            # BOOKING MODULE
            with gr.TabItem("Lecture Hall Booking"):
                gr.Markdown("### Secure a Lecture Hall\n*Note: Exclusive halls are restricted to Lecturers.*")
                hall_dd = gr.Dropdown(choices=ALL_HALLS, label="Select Hall")
                book_date = gr.Textbox(label="Date (YYYY-MM-DD)", placeholder="e.g., 2026-05-25")
                book_time = gr.Textbox(label="Time Frame", placeholder="e.g., 10:00 AM - 12:00 PM")
                book_btn = gr.Button("Book Hall", variant="primary")
                book_status = gr.Textbox(label="Booking Status", interactive=False)

            # MESSAGING MODULE
            with gr.TabItem("Secure Messaging & Files"):
                gr.Markdown("### Encrypted Communications & File Sharing")
                with gr.Row():
                    with gr.Column(scale=2):
                        chat_window = gr.TextArea(label="Message Board", lines=15, interactive=False)
                        refresh_btn = gr.Button("Refresh Messages")
                    
                    with gr.Column(scale=1):
                        msg_input = gr.Textbox(label="New Message", lines=3)
                        file_input = gr.File(label="Upload Document (.pdf, .docx, .xlsx, .pptx)")
                        send_btn = gr.Button("Send", variant="primary")
                        msg_status = gr.Textbox(label="Status", interactive=False)

    # --- Event Wiring ---
    
    # Auth Events
    auth_btn.click(
        fn=process_auth,
        inputs=[auth_mode, auth_role, auth_id, auth_name, auth_pass],
        outputs=[current_user, system_message]
    ).then(
        fn=handle_ui_transition,
        inputs=[current_user],
        outputs=[auth_panel, dashboard_panel]
    )

    logout_btn.click(
        fn=logout,
        outputs=[current_user, system_message]
    ).then(
        fn=handle_ui_transition,
        inputs=[current_user],
        outputs=[auth_panel, dashboard_panel]
    )

    # Booking Events
    book_btn.click(
        fn=book_lecture_hall,
        inputs=[current_user, hall_dd, book_date, book_time],
        outputs=book_status
    )

    # Messaging Events
    send_btn.click(
        fn=send_message_and_file,
        inputs=[current_user, msg_input, file_input],
        outputs=msg_status
    ).then(
        fn=fetch_messages,
        outputs=chat_window
    )
    
    refresh_btn.click(
        fn=fetch_messages,
        outputs=chat_window
    )
    
    # Auto-load messages on dashboard open
    current_user.change(
        fn=fetch_messages,
        outputs=chat_window
    )

if __name__ == "__main__":
    app.launch(server_name="127.0.0.1", server_port=7862, share=True, prevent_thread_lock=True)