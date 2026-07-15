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

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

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
    decrypted = cipher.decrypt(encrypted_message.encode())
    return decrypted.decode()


def extract_file_path(uploaded_file):
    """
    Extract the actual file path from a Gradio file input.
    """
    if uploaded_file is None:
        return None

    if isinstance(uploaded_file, str):
        return uploaded_file

    if isinstance(uploaded_file, dict):
        if "tmp_path" in uploaded_file:
            return uploaded_file["tmp_path"]
        if "name" in uploaded_file and "data" not in uploaded_file:
            return uploaded_file["name"]
        if "name" in uploaded_file and "data" in uploaded_file:
            return uploaded_file

    if hasattr(uploaded_file, "name") and hasattr(uploaded_file, "read"):
        return uploaded_file

    return None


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

    source = extract_file_path(uploaded_file)

    if source:
        if isinstance(source, dict) and "name" in source and "data" in source:
            filename = os.path.basename(source["name"])
            file_path = os.path.join(UPLOAD_FOLDER, filename)
            with open(file_path, "wb") as destination:
                data = source["data"]
                if isinstance(data, str):
                    data = data.encode()
                destination.write(data)
        elif isinstance(source, str):
            filename = os.path.basename(source)
            file_path = os.path.join(UPLOAD_FOLDER, filename)
            with open(source, "rb") as source_file:
                with open(file_path, "wb") as destination:
                    destination.write(source_file.read())
        elif hasattr(source, "read"):
            filename = os.path.basename(getattr(source, "name", "uploaded_file"))
            file_path = os.path.join(UPLOAD_FOLDER, filename)
            with open(file_path, "wb") as destination:
                destination.write(source.read())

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
