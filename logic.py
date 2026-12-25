"""Rules for Kenz Auto Spa bookings and enquiries. No database in here."""
import re
import time

# The studio tells people this before they book, not after a miss.
NO_SHOW_POLICY = (
    "Please give us at least 4 hours notice if you need to move your slot. "
    "First missed appointment: a friendly warning. Second: a small fee of "
    "50 EGP. Third: the full booking fee. Emergencies happen, talk to us "
    "and we can waive it."
)
SMALL_FEE = 50
MIN_FILL_SECONDS = 3
MAX_PER_IP_PER_HOUR = 5
LINK_REVIEW_COUNT = 3


def no_show_fee(missed_before, booking_fee, waived=False):
    """Progressive fee: warning, then small, then full. Owner can waive."""
    if waived or missed_before <= 0:
        return 0
    if missed_before == 1:
        return min(SMALL_FEE, booking_fee)
    return booking_fee


def spam_verdict(honeypot, shown_at, now, recent_from_ip, message):
    """Layered check, in server order. Returns (action, reason).

    action is 'accept', 'pretend' (fake success, bot learns nothing),
    'reject' (tell the human), or 'review' (hold for the owner).
    """
    if honeypot.strip():
        return "pretend", "honeypot filled"
    if now - shown_at < MIN_FILL_SECONDS:
        return "reject", "That came back a bit too fast. Please try again."
    if recent_from_ip >= MAX_PER_IP_PER_HOUR:
        return "reject", "Too many messages from this connection. Please call us instead."
    if len(re.findall(r"https?://|www\.", message, re.I)) >= LINK_REVIEW_COUNT:
        return "review", "many links"
    return "accept", ""


def check_booking(name, phone, service, date, slot):
    """Field errors as {field: message}. Messages say how to fix it."""
    errors = {}
    if len(name.strip()) < 2:
        errors["name"] = "Please write your name so we can greet you properly."
    digits = re.sub(r"\D", "", phone)
    if not (10 <= len(digits) <= 15):
        errors["phone"] = "Please write a phone number we can reach, like 0100 123 4567."
    if not service:
        errors["service"] = "Please choose a service."
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date or ""):
        errors["date"] = "Please pick a date."
    elif date < time.strftime("%Y-%m-%d"):
        errors["date"] = "That date has passed. Please pick a coming day."
    if not re.fullmatch(r"\d{2}:\d{2}", slot or ""):
        errors["slot"] = "Please pick a time."
    return errors


def check_enquiry(name, phone, message):
    errors = {}
    if len(name.strip()) < 2:
        errors["name"] = "Please write your name."
    if len(re.sub(r"\D", "", phone)) < 10:
        errors["phone"] = "Please write a phone number we can reach."
    if len(message.strip()) < 5:
        errors["message"] = "Please write a few words about what you need."
    if len(message) > 1000:
        errors["message"] = "That is longer than we can read here. Please keep it under 1000 characters."
    return errors


def follow_up_text(customer, service):
    """Personal, short, and it asks for the review while they are happy."""
    first = customer.split()[0] if customer.split() else customer
    return (f"Hi {first}, hope the {service} still looks good. "
            "Anything you want us to check next visit? "
            "If you were happy, a Google review helps us a lot.")


CARE_PLAN = {
    "deliverables": ["Monthly security check", "Verified backup",
                     "Service, price and FAQ updates",
                     "Local profile and review check", "Short monthly report"],
    "revisions": "2 rounds of small content changes a month",
    "response": "Reply within one working day",
    "cap": "Up to 3 hours of work a month, extra work quoted before it starts",
}
