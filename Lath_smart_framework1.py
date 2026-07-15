import streamlit as st
import sqlite3
import re
import os
import hashlib
import shutil
import datetime
import pandas as pd
import numpy as np
from cryptography.fernet import Fernet

# --- 1. CONFIGURATION & DATABASE ENGINE ---
DB_NAME = "lautech_collab.db"
UPLOAD_DIR = "uploads"

def get_db_connection():
    conn = sqlite3.connect(DB_NAME, timeout=15.0)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")  
    return conn

def init_db():
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id TEXT PRIMARY KEY,
                full_name TEXT NOT NULL,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                role TEXT NOT NULL
            )
        ''')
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
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sender_id TEXT NOT NULL,
                sender_username TEXT NOT NULL,
                message_text BLOB, 
                file_path TEXT,
                file_name TEXT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(sender_id) REFERENCES users(user_id)
            )
        ''')
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_bookings_lookup ON bookings (hall_name, booking_date, booking_time);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_messages_time ON messages (timestamp DESC);")
        conn.commit()
    os.makedirs(UPLOAD_DIR, exist_ok=True)

init_db()

# --- 2. CRYPTOGRAPHIC UTILITIES ---
SECRET_KEY_FILE = "secret.key"
if not os.path.exists(SECRET_KEY_FILE):
    key = Fernet.generate_key()
    with open(SECRET_KEY_FILE, "wb") as key_file:
        key_file.write(key)
else:
    with open(SECRET_KEY_FILE, "rb") as key_file:
        key = key_file.read()

cipher_suite = Fernet(key)

# --- 3. UTILITIES & DATA CONSTANTS ---
ALLOWED_EXTENSIONS = {'doc', 'docx', 'pdf', 'ppt', 'pptx', 'xlsx', 'png', 'jpg', 'jpeg'}
GENERAL_HALLS = ["1200 LT", "SIFAX LT", "MKO LT", "250 LT", "1000 FAG", "1000 FMGS", "1500 CHS", "FPAS LT"]
EXCLUSIVE_HALLS = ["THE GREAT HALL", "THE HALL", "AMPHITHEATRE"]
ALL_HALLS = GENERAL_HALLS + EXCLUSIVE_HALLS

def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

def generate_username(full_name: str) -> str:
    parts = full_name.strip().split()
    if len(parts) >= 3:
        return f"{parts[0][0].upper()}{parts[1][0].upper()}{parts[-1].capitalize()}"
    elif len(parts) == 2:
        return f"{parts[0][0].upper()}{parts[-1].capitalize()}"
    return parts[0].capitalize() if parts else "UnknownUser"

# --- 4. BACKEND BUSINESS LOGIC ---
def register_user(user_id, full_name, password, role):
    user_id = str(user_id).strip()
    password = str(password).strip()
    
    if role == "Student":
        if not re.match(r"^(2021|2022|2023|2024|2025)\d{6}$", user_id):
            return False, "Invalid Student ID. Must be 10 integers starting with 2021-2025."
    elif role == "Lecturer":
        if not (1 <= len(user_id) <= 14) or not user_id.isalnum():
            return False, "Invalid Staff ID. Must be up to 14 alphanumeric characters."

    if len(password) < 8 or not password.isalnum():
        return False, "Password must be at least 8 alphanumeric characters."

    username = generate_username(full_name)
    hashed_pw = hash_password(password)

    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("INSERT INTO users (user_id, full_name, username, password, role) VALUES (?, ?, ?, ?, ?)",
                           (user_id, full_name, username, hashed_pw, role))
            conn.commit()
        return True, f"Registration successful! Username generated: {username}"
    except sqlite3.IntegrityError:
        return False, "Error: User ID or Username already exists."

def login_user(user_id, password):
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT user_id, full_name, username, role FROM users WHERE user_id=? AND password=?", 
                       (user_id, hash_password(password)))
        user = cursor.fetchone()
    if user:
        return True, {"user_id": user[0], "full_name": user[1], "username": user[2], "role": user[3]}
    return False, "Invalid User ID or Password."

def reset_forgotten_password(user_id, full_name, new_password):
    if len(new_password) < 8 or not new_password.isalnum():
        return False, "Password must be at least 8 alphanumeric characters."

    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT 1 FROM users WHERE user_id=? AND LOWER(full_name)=LOWER(?)", (user_id, full_name.strip()))
        if not cursor.fetchone():
            return False, "Security Check Failed: ID and Full Name do not match our records."
        
        cursor.execute("UPDATE users SET password=? WHERE user_id=?", (hash_password(new_password), user_id))
        conn.commit()
    return True, "Password Reset Successful! Please change action to Login."

def book_lecture_hall(user_data, hall_name, date, hour, minute, am_pm):
    if hall_name in EXCLUSIVE_HALLS and user_data["role"] != "Lecturer":
        return f"❌ Access Denied: {hall_name} is reserved for Lecturers."

    formatted_time = f"{hour}:{minute} {am_pm}"
    date_str = str(date)

    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT 1 FROM bookings WHERE hall_name=? AND booking_date=? AND booking_time=? LIMIT 1", 
                       (hall_name, date_str, formatted_time))
        if cursor.fetchone():
            return f"❌ Conflict: {hall_name} is already booked on {date_str} at {formatted_time}."

        cursor.execute("INSERT INTO bookings (hall_name, booking_date, booking_time, booked_by) VALUES (?, ?, ?, ?)",
                       (hall_name, date_str, formatted_time, user_data["user_id"]))
        conn.commit()
    return f"✅ Success: {hall_name} booked for {date_str} at {formatted_time}."

def send_message_and_file(user_data, message_text, uploaded_file):
    encrypted_msg = cipher_suite.encrypt(message_text.encode()) if message_text else b""
    saved_file_path, original_filename = None, None
    
    if uploaded_file:
        original_filename = uploaded_file.name
        ext = original_filename.rsplit('.', 1)[1].lower() if '.' in original_filename else ''
        if ext not in ALLOWED_EXTENSIONS:
            return "❌ Invalid file type."
        
        saved_file_path = os.path.join(UPLOAD_DIR, f"{user_data['user_id']}_{original_filename}")
        with open(saved_file_path, "wb") as f:
            f.write(uploaded_file.getbuffer())

    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO messages (sender_id, sender_username, message_text, file_path, file_name)
            VALUES (?, ?, ?, ?, ?)
        ''', (user_data["user_id"], user_data["username"], encrypted_msg, saved_file_path, original_filename))
        conn.commit()
    return "✅ Message sent securely!"

def fetch_messages_and_files():
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT sender_id, sender_username, message_text, file_path, file_name, timestamp FROM messages ORDER BY timestamp DESC")
        rows = cursor.fetchall()
    
    chat_display = []
    file_list = []
    for row in rows:
        sender_id, sender_username, msg_blob, file_path, file_name, timestamp = row
        decrypted_msg = cipher_suite.decrypt(msg_blob).decode() if msg_blob else ""
        display_str = f"[{timestamp}] {sender_username} ({sender_id}): {decrypted_msg}"
        if file_name:
            display_str += f" 📎 [Attached File: {file_name}]"
            if file_path and os.path.exists(file_path):
                file_list.append({"name": file_name, "path": file_path})
        chat_display.append(display_str)
        
    return ("\n".join(chat_display) if chat_display else "No messages yet."), file_list

# --- 5. INITIAL SESSION SETTINGS ---
if "user_data" not in st.session_state:
    st.session_state.user_data = None

st.set_page_config(page_title="LAUTECH Collab Space", layout="wide")

# --- 6. DESIGN SYSTEM STYLING ENGINE (AUTO-THEME VARIABLES) ---
st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Inter', sans-serif !important;
    }
    
    /* Modern Adaptive Cards: Uses Streamlit's native background colors dynamically */
    div[data-testid="stForm"], div[data-testid="element-container"] > div:has(div.stContainer) {
        border-radius: 12px !important;
        border: 1px solid var(--secondary-background-color) !important;
        background-color: var(--secondary-background-color) !important;
        box-shadow: 0 4px 6px -1px rgba(0,0,0,0.05), 0 2px 4px -1px rgba(0,0,0,0.02) !important;
    }
    
    /* Auto-Theme Forms and Text Inputs */
    .stTextInput>div>div>input, .stSelectbox>div>div>div, .stTextArea>div>div>textarea {
        border-radius: 8px !important;
        border: 1px solid rgba(128, 128, 128, 0.2) !important;
        background-color: var(--background-color) !important;
        color: var(--text-color) !important;
        transition: all 0.2s ease-in-out !important;
    }
    
    /* Highlight borders on focus using brand primary color dynamically */
    .stTextInput>div>div>input:focus, .stSelectbox>div>div>div:focus {
        border-color: var(--primary-color) !important;
        box-shadow: 0 0 0 3px rgba(2, 132, 199, 0.15) !important;
    }
    
    /* Clean Adaptive Tab Interfaces */
    button[data-baseweb="tab"] {
        font-size: 15px !important;
        font-weight: 500 !important;
        color: var(--text-color) !important;
        opacity: 0.7;
    }
    
    button[data-baseweb="tab"][aria-selected="true"] {
        color: var(--primary-color) !important;
        border-bottom-color: var(--primary-color) !important;
        opacity: 1 !important;
    }

    /* Custom HTML elements using CSS variables for high contrast */
    .dynamic-title {
        color: var(--primary-color) !important;
        font-size: 2.5rem;
        font-weight: 700;
    }
    
    .dynamic-subtitle {
        color: var(--text-color) !important;
        opacity: 0.7;
        font-size: 1.1rem;
        margin-top: -10px;
    }

    .profile-card {
        background-color: var(--background-color) !important; 
        border: 1px solid rgba(128, 128, 128, 0.15);
        padding: 15px; 
        border-radius: 10px; 
        margin-bottom: 20px;
    }
    </style>
""", unsafe_allow_html=True)

# --- UI DESIGN: GATEWAY LAYER ---
if st.session_state.user_data is None:
    # Stylized Top Brand Banner (Theme-adaptive typography)
    st.markdown("<div style='text-align: center; padding: 2rem 0;'><h1 class='dynamic-title'>🎓 LAUTECH</h1><p class='dynamic-subtitle'>Smart University Collaboration & Resource Hub</p></div>", unsafe_allow_html=True)
    
    col_layout, col_card, col_layout2 = st.columns([1, 2, 1])
    
    with col_card:
        with st.container(border=True):
            st.markdown("<h3 style='text-align: center; font-weight: 600; margin-bottom: 20px;'>Secure Authentication Gate</h3>", unsafe_allow_html=True)
            auth_mode = st.radio("Access Strategy", ["Login", "Sign Up", "Forgot Password"], horizontal=True, label_visibility="collapsed")
            
            st.markdown("<hr style='margin: 15px 0; border: 0; border-top: 1px solid rgba(128,128,128,0.15);' />", unsafe_allow_html=True)
            
            auth_role = st.radio("Identity Profile", ["Student", "Lecturer"], horizontal=True)
            auth_id = st.text_input("User ID (Matric No / Staff ID)", placeholder="e.g., 2021123456")
            
            auth_name = ""
            if auth_mode in ["Sign Up", "Forgot Password"]:
                auth_name = st.text_input("Full Name", placeholder="Firstname Middlename Surname")
                
            pass_label = "New Password (8 Alphanumeric Chars)" if auth_mode == "Forgot Password" else "Password"
            auth_pass = st.text_input(pass_label, type="password", placeholder="••••••••")
            
            st.markdown("<div style='height: 15px;'></div>", unsafe_allow_html=True)
            
            if st.button("Authenticate Request", type="primary", use_container_width=True):
                if auth_mode == "Sign Up":
                    success, msg = register_user(auth_id, auth_name, auth_pass, auth_role)
                    if success: st.success(msg)
                    else: st.error(msg)
                elif auth_mode == "Forgot Password":
                    success, msg = reset_forgotten_password(auth_id, auth_name, auth_pass)
                    if success: st.success(msg)
                    else: st.error(msg)
                else: # Login
                    success, result = login_user(auth_id, auth_pass)
                    if success:
                        st.session_state.user_data = result
                        st.rerun()
                    else:
                        st.error(result)

# --- UI DESIGN: INTERACTIVE DASHBOARD LAYER ---
else:
    user = st.session_state.user_data
    
    # Custom Modernized Adaptive Sidebar Configuration
    st.sidebar.markdown("<div style='text-align: center; padding: 1rem 0;'><h2 style='color: var(--primary-color); margin-bottom: 0;'>CollabSpace</h2><small style='color: var(--text-color); opacity: 0.6;'>Active Session Engine</small></div>", unsafe_allow_html=True)
    st.sidebar.markdown("<hr style='border-color: rgba(128, 128, 128, 0.2); margin-top: 10px;' />", unsafe_allow_html=True)
    
    # Adaptive Side Profile Card
    st.sidebar.markdown(f"""
    <div class='profile-card'>
        <small style='color: var(--text-color); opacity: 0.6; font-size: 0.75rem; font-weight: 600;'>USER PROFILE</small>
        <p style='color: var(--text-color); font-weight: 600; margin: 0;'>{user['username']}</p>
        <p style='color: var(--primary-color); font-size: 0.85rem; margin: 0;'>ID: {user['user_id']}</p>
        <div style='margin-top: 8px;'>
            <span style='background-color: var(--primary-color); color: #ffffff; padding: 3px 10px; border-radius: 12px; font-size: 0.75rem; font-weight: 500;'>{user['role']}</span>
        </div>
    </div>
    """, unsafe_allow_html=True)
    
    if st.sidebar.button("System Disconnect", type="secondary", use_container_width=True):
        st.session_state.user_data = None
        st.rerun()

    # Main Canvas Header
    st.markdown("<h2 style='font-weight: 700; margin-bottom: 20px;'>🏢 Multi-Functional Workspace Panel</h2>", unsafe_allow_html=True)
    
    tab1, tab2, tab3 = st.tabs([
        "🏛️ Lecture Hall Booking Engine", 
        "💬 Encrypted Chat Room & Files",
        "📈 Predictive Analytics Dashboard"
    ])
    
    # 1. BOOKING ENGINE TAB
    with tab1:
        st.markdown("<p style='opacity: 0.7; margin-bottom: 20px;'>Configure spatial reservations with automatic collision constraints.</p>", unsafe_allow_html=True)
        col_b1, col_b2 = st.columns([1, 2], gap="large")
        
        with col_b1:
            with st.container(border=True):
                st.markdown("<h4 style='font-weight: 600; margin-bottom: 15px;'>Reservation Configurator</h4>", unsafe_allow_html=True)
                hall_dd = st.selectbox("Target Lecture Room", ALL_HALLS)
                book_date = st.date_input("Allocation Date")
                
                st.markdown("<small style='opacity: 0.7;'>Execution Time Slot</small>", unsafe_allow_html=True)
                t_col1, t_col2, t_col3 = st.columns(3)
                with t_col1:
                    book_hour = st.selectbox("Hour", [str(i).zfill(2) for i in range(1, 13)], index=9)
                with t_col2:
                    book_min = st.selectbox("Min", ["00", "15", "30", "45"])
                with t_col3:
                    book_ampm = st.radio("Period", ["AM", "PM"], horizontal=True)
                    
                st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)
                if st.button("Authorize Reservation", type="primary", use_container_width=True):
                    res = book_lecture_hall(user, hall_dd, book_date, book_hour, book_min, book_ampm)
                    if "❌" in res: st.error(res)
                    else: st.success(res)
                
        with col_b2:
            with st.container(border=True):
                st.markdown("<h4 style='font-weight: 600; margin-bottom: 15px;'>Active Reservation Ledger</h4>", unsafe_allow_html=True)
                with get_db_connection() as conn:
                    bookings_df = pd.read_sql_query("SELECT hall_name AS 'Hall Name', booking_date AS 'Date Requested', booking_time AS 'Time Slot', booked_by AS 'User Reference' FROM bookings", conn)
                
                if bookings_df.empty:
                    st.info("No bookings are currently saved in the database.")
                else:
                    st.dataframe(bookings_df, use_container_width=True, hide_index=True)

    # 2. SECURE CHAT TAB
    with tab2:
        st.markdown("<p style='opacity: 0.7; margin-bottom: 20px;'>Transmit secure payload bytes globally over encrypted channels.</p>", unsafe_allow_html=True)
        chat_logs, files_to_share = fetch_messages_and_files()
        
        col_c1, col_c2 = st.columns([2, 1], gap="large")
        
        with col_c1:
            with st.container(border=True):
                st.markdown("<h4 style='font-weight: 600; margin-bottom: 15px;'>Protected Cryptographic Message Stream</h4>", unsafe_allow_html=True)
                st.text_area("Message Feed", value=chat_logs, height=350, disabled=True, label_visibility="collapsed")
                
                col_btn1, col_btn2 = st.columns([3, 1])
                with col_btn2:
                    if st.button("🔄 Sync Feed", use_container_width=True):
                        st.rerun()
                
        with col_c2:
            with st.container(border=True):
                st.markdown("<h4 style='font-weight: 600; margin-bottom: 15px;'>Transmit Packets</h4>", unsafe_allow_html=True)
                msg_input = st.text_area("Enter Broadcast Message", height=100, placeholder="Type encrypted packets here...")
                file_input = st.file_uploader("Attach Shared Document", type=list(ALLOWED_EXTENSIONS))
                
                st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)
                if st.button("Dispatch Secure Stream", type="primary", use_container_width=True):
                    if msg_input or file_input:
                        status = send_message_and_file(user, msg_input, file_input)
                        st.toast(status)
                        st.rerun()
                    else:
                        st.warning("Please type a message or upload a file before sending.")
                    
        st.markdown("<div style='height: 20px;'></div>", unsafe_allow_html=True)
        
        with st.container(border=True):
            st.markdown("<h4 style='font-weight: 600; margin-bottom: 10px;'>📥 Download Center Resources (Accessible Globally)</h4>", unsafe_allow_html=True)
            if files_to_share:
                col_f1, col_f2, col_f3 = st.columns(3)
                for index, file_item in enumerate(files_to_share):
                    with open(file_item["path"], "rb") as file_bytes:
                        target_col = [col_f1, col_f2, col_f3][index % 3]
                        with target_col:
                            target_col.download_button(
                                label=f"⬇️ {file_item['name']}",
                                data=file_bytes.read(),
                                file_name=file_item["name"],
                                key=f"{file_item['path']}_{index}",
                                use_container_width=True
                            )
            else:
                st.info("No active files are shared across the collaboration system.")

    # 3. DATA SCIENCE / PREDICTIVE TAB
    with tab3:
        st.markdown("<p style='opacity: 0.7; margin-bottom: 20px;'>Statistical planning tools designed to evaluate spatial-temporal traffic distributions.</p>", unsafe_allow_html=True)
        
        with get_db_connection() as conn:
            df_analytics = pd.read_sql_query("SELECT hall_name, booking_date, booking_time FROM bookings", conn)
            
        if df_analytics.empty:
            st.warning("⚠️ High-fidelity visual metrics will render here once users register bookings in the platform database.")
        else:
            col_an1, col_an2 = st.columns(2, gap="large")
            
            with col_an1:
                with st.container(border=True):
                    st.markdown("<h4 style='font-weight: 600; margin-bottom: 15px; text-align: center;'>Busiest Lecture Halls</h4>", unsafe_allow_html=True)
                    hall_counts = df_analytics['hall_name'].value_counts()
                    st.bar_chart(hall_counts, color="#0284c7")
                
            with col_an2:
                with st.container(border=True):
                    st.markdown("<h4 style='font-weight: 600; margin-bottom: 15px; text-align: center;'>Weekly System Demand Timeline</h4>", unsafe_allow_html=True)
                    df_analytics['parsed_date'] = pd.to_datetime(df_analytics['booking_date'], errors='coerce')
                    df_analytics['day_name'] = df_analytics['parsed_date'].dt.day_name()
                    day_trends = df_analytics['day_name'].value_counts().reindex(
                        ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
                    ).fillna(0)
                    st.line_chart(day_trends, color="#f43f5e")

        st.markdown("<div style='height: 15px;'></div>", unsafe_allow_html=True)
        
        with st.container(border=True):
            st.markdown("<h4 style='font-weight: 600; margin-bottom: 10px;'>🔮 Space Collision & Traffic Demand Estimator</h4>", unsafe_allow_html=True)
            st.markdown("<p style='opacity: 0.7; font-size: 0.9rem;'>Heuristic analysis using local spatial parameters, weekdays, and temporal peak structures.</p>", unsafe_allow_html=True)
            
            col_p1, col_p2 = st.columns([1, 1], gap="large")
            with col_p1:
                pred_hall = st.selectbox("Predictive Area Parameter", ALL_HALLS, key="pred_hall")
                pred_date = st.date_input("Predictive Date Window", key="pred_date")
                pred_hour = st.slider("Target Block Hour (24h)", min_value=8, max_value=20, value=12)
                
            with col_p2:
                day_of_week = pred_date.weekday()
                base_prob = 0.15
                
                if day_of_week < 3: base_prob += 0.30
                elif day_of_week < 5: base_prob += 0.15
                
                if 10 <= pred_hour <= 15: base_prob += 0.35
                elif 8 <= pred_hour < 10 or 15 < pred_hour <= 17: base_prob += 0.15
                    
                if pred_hall in EXCLUSIVE_HALLS: base_prob += 0.15
                    
                congestion_prob = min(max(base_prob, 0.05), 0.95)
                percentage = int(congestion_prob * 100)
                
                st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)
                st.metric(
                    label="Calculated System Friction Score", 
                    value=f"{percentage}%", 
                    delta="Friction Safe Zone" if congestion_prob < 0.4 else "High Traffic Density Alert",
                    delta_color="inverse"
                )
                
                if congestion_prob < 0.4:
                    st.success("🟢 **Recommendation:** Clear to book! Expected scheduling friction is very low.")
                elif congestion_prob < 0.7:
                    st.warning("🟡 **Recommendation:** Moderate Demand. Consider moving your schedule 1-2 hours earlier or later to guarantee access.")
                else:
                    st.error("🔴 **Recommendation:** Heavy Congestion Danger. Highly sought-after slot. Prepare an alternative venue plan.")