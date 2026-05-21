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
