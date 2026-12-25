"""SQLite storage for Kenz Auto Spa. Parameterised queries only."""
import hashlib
import os
import secrets
import sqlite3
import time

BASE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE, "kenz.db")

# One source for name/address/phone so every page and the schema match.
BUSINESS = {
    "name": "Kenz Auto Spa",
    "address": "12 Road 9, Maadi, Cairo",
    "phone": "+20 100 123 4567",
    "hours": "Sat-Thu 10:00-22:00, Fri 14:00-22:00",
    "profile_url": "https://www.google.com/maps/search/Kenz+Auto+Spa+Maadi",
}


def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000)
    return f"{salt}${digest.hex()}"


def check_password(password, stored):
    salt = stored.split("$")[0]
    return secrets.compare_digest(hash_password(password, salt), stored)


def init_db(path=None):
    conn = sqlite3.connect(path or DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS owner (username TEXT PRIMARY KEY, password TEXT);
    CREATE TABLE IF NOT EXISTS services (id INTEGER PRIMARY KEY, name TEXT, price INTEGER, minutes INTEGER);
    CREATE TABLE IF NOT EXISTS faqs (id INTEGER PRIMARY KEY, question TEXT, answer TEXT);
    CREATE TABLE IF NOT EXISTS bookings (
        id INTEGER PRIMARY KEY, token TEXT UNIQUE, name TEXT, phone TEXT,
        car TEXT, preference TEXT, service_id INTEGER, date TEXT, slot TEXT,
        status TEXT DEFAULT 'unconfirmed', fee INTEGER DEFAULT 0, created REAL);
    CREATE TABLE IF NOT EXISTS waitlist (
        id INTEGER PRIMARY KEY, name TEXT, phone TEXT, service_id INTEGER,
        date TEXT, status TEXT DEFAULT 'waiting', offered TEXT DEFAULT '');
    CREATE TABLE IF NOT EXISTS enquiries (
        id INTEGER PRIMARY KEY, name TEXT, phone TEXT, message TEXT,
        status TEXT DEFAULT 'new', created REAL);
    CREATE TABLE IF NOT EXISTS submissions (ip TEXT, created REAL);
    CREATE TABLE IF NOT EXISTS log (id INTEGER PRIMARY KEY, text TEXT, created REAL);
    """)
    if not conn.execute("SELECT 1 FROM owner").fetchone():
        conn.execute("INSERT INTO owner VALUES ('owner', ?)",
                     (hash_password("kenz-owner-demo"),))
        conn.executemany("INSERT INTO services (name, price, minutes) VALUES (?,?,?)", [
            ("Exterior wash and wax", 350, 60),
            ("Interior deep clean", 600, 120),
            ("Full detailing", 1500, 240),
            ("Ceramic coating check", 250, 45),
        ])
        conn.executemany("INSERT INTO faqs (question, answer) VALUES (?,?)", [
            ("Where are you?", BUSINESS["address"] + ". Parking is in front of the studio."),
            ("How long does full detailing take?", "About four hours. We confirm the finish time when you book."),
            ("Can I move my booking?", "Yes, use the link in your confirmation. Four hours notice helps us fill the slot."),
        ])
        today = time.strftime("%Y-%m-%d")
        conn.executemany(
            "INSERT INTO bookings (token,name,phone,car,preference,service_id,date,slot,status,created)"
            " VALUES (?,?,?,?,?,?,?,?,?,?)", [
                (secrets.token_urlsafe(12), "Omar Adel", "01001234567", "Hyundai Tucson",
                 "No strong scents inside", 3, today, "12:00", "confirmed", time.time()),
                (secrets.token_urlsafe(12), "Sara Nabil", "01112345678", "Kia Cerato",
                 "Pet hair on back seat", 2, today, "16:00", "unconfirmed", time.time()),
            ])
        conn.execute("INSERT INTO waitlist (name,phone,service_id,date) VALUES (?,?,?,?)",
                     ("Karim Samy", "01221234567", 1, today))
    conn.commit()
    return conn


def log(conn, text):
    conn.execute("INSERT INTO log (text, created) VALUES (?,?)", (text, time.time()))
    conn.commit()


def services(conn):
    return conn.execute("SELECT * FROM services ORDER BY price").fetchall()


def faqs(conn):
    return conn.execute("SELECT * FROM faqs ORDER BY id").fetchall()


def service(conn, service_id):
    return conn.execute("SELECT * FROM services WHERE id=?", (service_id,)).fetchone()


def slot_taken(conn, date, slot, ignore_id=0):
    row = conn.execute(
        "SELECT 1 FROM bookings WHERE date=? AND slot=? AND id<>? "
        "AND status IN ('unconfirmed','confirmed')", (date, slot, ignore_id)).fetchone()
    return row is not None


def add_booking(conn, name, phone, car, preference, service_id, date, slot):
    token = secrets.token_urlsafe(16)
    cur = conn.execute(
        "INSERT INTO bookings (token,name,phone,car,preference,service_id,date,slot,created)"
        " VALUES (?,?,?,?,?,?,?,?,?)",
        (token, name, phone, car, preference, service_id, date, slot, time.time()))
    conn.commit()
    return cur.lastrowid, token


def booking_by_token(conn, token):
    return conn.execute(
        "SELECT b.*, s.name AS service, s.price FROM bookings b "
        "JOIN services s ON s.id=b.service_id WHERE b.token=?", (token,)).fetchone()


def bookings(conn, status=None):
    sql = ("SELECT b.*, s.name AS service, s.price FROM bookings b "
           "JOIN services s ON s.id=b.service_id ")
    if status:
        return conn.execute(sql + "WHERE b.status=? ORDER BY b.date,b.slot", (status,)).fetchall()
    return conn.execute(sql + "ORDER BY b.date,b.slot").fetchall()


def set_status(conn, booking_id, status, fee=0):
    conn.execute("UPDATE bookings SET status=?, fee=? WHERE id=?", (status, fee, booking_id))
    conn.commit()


def missed_count(conn, phone):
    return conn.execute(
        "SELECT COUNT(*) c FROM bookings WHERE phone=? AND status='no-show'",
        (phone,)).fetchone()["c"]


def offer_waitlist(conn, date, slot):
    """First person waiting for that day gets the freed slot offered."""
    row = conn.execute(
        "SELECT * FROM waitlist WHERE date=? AND status='waiting' ORDER BY id LIMIT 1",
        (date,)).fetchone()
    if row:
        conn.execute("UPDATE waitlist SET status='offered', offered=? WHERE id=?",
                     (slot, row["id"]))
        conn.commit()
        return row
    return None


def recent_submissions(conn, ip):
    return conn.execute(
        "SELECT COUNT(*) c FROM submissions WHERE ip=? AND created>?",
        (ip, time.time() - 3600)).fetchone()["c"]


def note_submission(conn, ip):
    conn.execute("INSERT INTO submissions VALUES (?,?)", (ip, time.time()))
    conn.commit()
