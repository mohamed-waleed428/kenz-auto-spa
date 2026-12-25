import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import logic
import store


def fresh():
    return store.init_db(":memory:")


def test_first_miss_is_a_warning():
    assert logic.no_show_fee(0, 1500) == 0


def test_second_miss_small_fee():
    assert logic.no_show_fee(1, 1500) == 50


def test_third_miss_full_fee():
    assert logic.no_show_fee(2, 1500) == 1500


def test_emergency_waiver():
    assert logic.no_show_fee(3, 1500, waived=True) == 0


def test_policy_told_before_booking():
    assert "First missed" in logic.NO_SHOW_POLICY


def test_honeypot_pretends_success():
    action, _ = logic.spam_verdict("http://spam", 0, 100, 0, "hi there")
    assert action == "pretend"


def test_time_trap_rejects_fast_bots():
    action, _ = logic.spam_verdict("", 100, 101, 0, "hello")
    assert action == "reject"


def test_rate_limit_per_ip():
    action, _ = logic.spam_verdict("", 0, 100, 5, "hello")
    assert action == "reject"


def test_many_links_held_for_review():
    msg = "see http://a.example http://b.example www.c.example please"
    action, _ = logic.spam_verdict("", 0, 100, 0, msg)
    assert action == "review"


def test_normal_enquiry_accepted():
    action, _ = logic.spam_verdict("", 0, 100, 1, "Do you detail SUVs?")
    assert action == "accept"


def test_booking_validation_messages():
    errors = logic.check_booking("", "12", "", "2020-01-01", "")
    assert set(errors) == {"name", "phone", "service", "date", "slot"}


def test_booking_ok():
    today = time.strftime("%Y-%m-%d")
    assert logic.check_booking("Omar Adel", "01001234567", "1", today, "12:00") == {}


def test_slot_cannot_double_book():
    conn = fresh()
    today = time.strftime("%Y-%m-%d")
    assert store.slot_taken(conn, today, "12:00")  # seeded Omar
    assert not store.slot_taken(conn, today, "18:00")


def test_cancel_offers_waitlist():
    conn = fresh()
    today = time.strftime("%Y-%m-%d")
    offered = store.offer_waitlist(conn, today, "12:00")
    assert offered["name"] == "Karim Samy"
    assert store.offer_waitlist(conn, today, "12:00") is None


def test_missed_count_by_phone():
    conn = fresh()
    booking = store.bookings(conn)[0]
    store.set_status(conn, booking["id"], "no-show", 0)
    assert store.missed_count(conn, booking["phone"]) == 1


def test_password_hashing():
    stored = store.hash_password("secret-pass")
    assert store.check_password("secret-pass", stored)
    assert not store.check_password("wrong", stored)


def test_follow_up_is_personal():
    text = logic.follow_up_text("Omar Adel", "Full detailing")
    assert text.startswith("Hi Omar") and "review" in text


def test_care_plan_has_boundaries():
    plan = logic.CARE_PLAN
    assert plan["deliverables"] and "hours" in plan["cap"]
    assert "working day" in plan["response"]


def test_business_details_single_source():
    assert store.BUSINESS["name"] == "Kenz Auto Spa"
    assert "Maadi" in store.BUSINESS["address"]


def test_injection_stored_as_text():
    conn = fresh()
    today = time.strftime("%Y-%m-%d")
    bid, token = store.add_booking(conn, "x'); DROP TABLE bookings;--",
                                   "01001234567", "", "", 1, today, "19:00")
    assert store.booking_by_token(conn, token)["id"] == bid
    assert store.bookings(conn)  # table still there
