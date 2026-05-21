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

    if hall_name in LECTURER_ONLY_HALLS:
        if role.lower() != "lecturer":
            return "Only lecturers can book this hall."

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
        connection.close()
        return "Hall already booked for that date/time."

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
