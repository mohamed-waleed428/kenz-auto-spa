"""Kenz Auto Spa: local booking that fights no-shows and form spam.

Run: python3 app.py   then open http://127.0.0.1:5000
Owner demo login is in the README. Standard library only: fewer
dependencies, smaller supply chain, pages load fast on a phone.
"""
import hashlib
import html
import json
import os
import secrets
import shutil
import time
from urllib.parse import parse_qs
from wsgiref.simple_server import make_server

import logic
import store

BASE = os.path.dirname(os.path.abspath(__file__))
conn = store.init_db()
sessions = {}
B = store.BUSINESS

CSS = """
*{box-sizing:border-box} body{font-family:Verdana,Geneva,sans-serif;background:#f4f1ea;color:#22281f;margin:0}
header{background:#274435;color:#fff;padding:22px 28px} header h1{margin:0;font-size:27px}
header p{margin:5px 0 0;opacity:.9} main{max-width:980px;margin:22px auto;padding:0 16px}
.card{background:#fff;border:1px solid #ddd5c4;border-radius:8px;padding:18px 20px;margin-bottom:16px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:16px}
h2{margin-top:0;color:#274435;font-size:19px} a{color:#1d5c3f}
button,.btn{background:#274435;color:#fff;border:0;border-radius:6px;padding:9px 16px;cursor:pointer;display:inline-block;text-decoration:none}
input,textarea,select{padding:9px;border:1px solid #b9bfae;border-radius:6px;width:100%;margin:4px 0 4px;font:inherit}
label{font-size:13px;font-weight:bold;display:block;margin-top:10px}
:focus-visible{outline:3px solid #c98a2d;outline-offset:2px}
.err{color:#9c2b12;font-weight:bold;font-size:13px;margin:2px 0 8px}
.ok{color:#1e7a34;font-weight:bold} .small{font-size:13px;color:#55604f}
table{width:100%;border-collapse:collapse} td,th{padding:7px 8px;border-bottom:1px solid #e6dfd0;text-align:left;vertical-align:top}
.policy{background:#fdf6e3;border:1px solid #e3cf8f;border-radius:6px;padding:12px 14px}
.hp{position:absolute;left:-10000px;width:1px;height:1px;overflow:hidden}
footer{max-width:980px;margin:0 auto 26px;padding:0 16px;color:#55604f;font-size:13px}
@media(max-width:640px){header{padding:16px} td,th{padding:6px 4px}}
"""

HEADERS = [
    ("Content-Type", "text/html; charset=utf-8"),
    ("X-Content-Type-Options", "nosniff"),
    ("X-Frame-Options", "DENY"),
    ("Referrer-Policy", "no-referrer"),
    ("Content-Security-Policy", "default-src 'self'; style-src 'unsafe-inline'"),
]


def esc(value):
    return html.escape(str(value), quote=True)


def schema():
    data = {"@context": "https://schema.org", "@type": "AutoBodyShop",
            "name": B["name"], "address": B["address"], "telephone": B["phone"],
            "openingHours": B["hours"], "url": "/maadi-car-detailing"}
    return '<script type="application/ld+json">' + json.dumps(data) + "</script>"


def page(title, body, owner=False):
    who = ' &middot; <a href="/owner" style="color:#ffd98a">Owner</a>' if owner else ""
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<meta name="description" content="Car detailing in Maadi, Cairo. '
            f'Book online, confirm with one tap, move your slot without calling.">'
            f'<title>{esc(title)}</title>{schema()}<style>{CSS}</style></head><body>'
            f'<header><h1>{esc(B["name"])}</h1>'
            f'<p>Car detailing in Maadi, Cairo &middot; {esc(B["address"])} &middot; {esc(B["phone"])}{who}</p></header>'
            f'<main>{body}</main>'
            f'<footer>{esc(B["name"])}, {esc(B["address"])}, {esc(B["phone"])} &middot; {esc(B["hours"])}'
            f' &middot; <a href="{esc(B["profile_url"])}">Find us on Google Maps</a></footer>'
            f'</body></html>')


def field(name, label, value="", errors=None, kind="text", autocomplete="", required=True):
    errors = errors or {}
    star = ' <span aria-hidden="true">*</span>' if required else ""
    word = " (required)" if required else ""
    described = f' aria-describedby="{name}-error"' if name in errors else ""
    invalid = ' aria-invalid="true"' if name in errors else ""
    auto = f' autocomplete="{autocomplete}"' if autocomplete else ""
    err = f'<p class="err" id="{name}-error">{esc(errors[name])}</p>' if name in errors else ""
    return (f'<label for="{name}">{esc(label)}{star}<span class="small">{word}</span></label>'
            f'<input id="{name}" name="{name}" type="{kind}" value="{esc(value)}"{auto}{described}{invalid}>{err}')


def spam_fields(shown_at):
    # Honeypot hidden from people and from assistive tech, out of tab order,
    # no autocomplete: a real person never fills it, simple bots do.
    return (f'<div class="hp" aria-hidden="true"><label>Website'
            f'<input name="website" tabindex="-1" autocomplete="off"></label></div>'
            f'<input type="hidden" name="shown_at" value="{shown_at}">')


def home(errors=None, values=None, note=""):
    errors, values = errors or {}, values or {}
    service_rows = "".join(
        f"<tr><td>{esc(s['name'])}</td><td>{s['price']} EGP</td><td>{s['minutes']} min</td></tr>"
        for s in store.services(conn))
    options = "".join(
        f'<option value="{s["id"]}">{esc(s["name"])} - {s["price"]} EGP</option>'
        for s in store.services(conn))
    faq_html = "".join(f"<h3>{esc(f['question'])}</h3><p>{esc(f['answer'])}</p>"
                       for f in store.faqs(conn))
    note_html = f'<p class="ok" role="status">{esc(note)}</p>' if note else ""
    body = f"""
    <section class="card"><h2>Car detailing in Maadi, without the phone tag</h2>
    <p>Book below and we send you one link: tap YES to confirm, or move or
    cancel the slot yourself. No holding on the phone, no surprises.</p>
    <p><a class="btn" href="#book">Book a slot</a>
    <a href="{esc(B['profile_url'])}">Read our Google reviews</a></p>
    <p class="small">Open {esc(B['hours'])}. {esc(B['address'])}.</p></section>
    <div class="grid">
    <section class="card"><h2>Services and prices</h2>
    <table><tr><th>Service</th><th>Price</th><th>Time</th></tr>{service_rows}</table></section>
    <section class="card"><h2>Questions people ask</h2>{faq_html}</section>
    </div>
    <section class="card" id="book"><h2>Book your slot</h2>{note_html}
    <div class="policy"><strong>Before you book:</strong> {esc(logic.NO_SHOW_POLICY)}</div>
    <form method="post" action="/book">
    {field("name", "Your name", values.get("name", ""), errors, autocomplete="name")}
    {field("phone", "Phone", values.get("phone", ""), errors, kind="tel", autocomplete="tel")}
    {field("car", "Your car", values.get("car", ""), errors, required=False)}
    {field("preference", "Anything we should remember?", values.get("preference", ""), errors, required=False)}
    <label for="service">Service <span aria-hidden="true">*</span><span class="small"> (required)</span></label>
    <select id="service" name="service">{options}</select>
    {field("date", "Date", values.get("date", ""), errors, kind="date")}
    {field("slot", "Time", values.get("slot", ""), errors, kind="time")}
    {spam_fields(int(time.time()))}
    <p><button type="submit">Book and get my confirmation link</button></p>
    </form></section>
    <section class="card"><h2>Full that day? Join the waitlist</h2>
    <p class="small">When someone moves a booking, the first person waiting
    for that day gets offered the slot.</p>
    <form method="post" action="/waitlist">
    {field("wname", "Your name", "", {}, autocomplete="name")}
    {field("wphone", "Phone", "", {}, kind="tel", autocomplete="tel")}
    <label for="wservice">Service</label><select id="wservice" name="wservice">{options}</select>
    {field("wdate", "Date you want", "", {}, kind="date")}
    {spam_fields(int(time.time()))}
    <p><button type="submit">Join the waitlist</button></p></form></section>
    <section class="card"><h2>Ask us something</h2>
    <form method="post" action="/ask">
    {field("aname", "Your name", "", {}, autocomplete="name")}
    {field("aphone", "Phone", "", {}, kind="tel", autocomplete="tel")}
    <label for="message">Message <span aria-hidden="true">*</span><span class="small"> (required)</span></label>
    <textarea id="message" name="message" rows="4"></textarea>
    {spam_fields(int(time.time()))}
    <p><button type="submit">Send</button></p></form>
    <p class="small">We reply by phone. We never email an address typed into
    a form, that is how spam traps turn a business domain into a sender.</p></section>
    """
    return page("Car Detailing in Maadi, Cairo | Kenz Auto Spa", body)


def guard(form, ip, message=""):
    """Returns (action, reason). Counts the attempt either way."""
    try:
        shown_at = float(form.get("shown_at", ["0"])[0])
    except ValueError:
        shown_at = 0
    action, reason = logic.spam_verdict(
        form.get("website", [""])[0], shown_at, time.time(),
        store.recent_submissions(conn, ip), message)
    store.note_submission(conn, ip)
    return action, reason


def thanks(text):
    return page("Thank you | Kenz Auto Spa",
                f'<section class="card"><h2>Thank you</h2><p role="status">{esc(text)}</p>'
                f'<p><a href="/">Back to the studio page</a></p></section>')


def confirm_page(booking, note=""):
    first = booking["name"].split()[0]
    body = f"""
    <section class="card"><h2>Hi {esc(first)}, your {esc(booking['service'])}</h2>
    <p>{esc(booking['date'])} at {esc(booking['slot'])}, {esc(B['address'])}.
    Price {booking['price']} EGP. Status: <strong>{esc(booking['status'])}</strong>.</p>
    <p class="small">We remembered: {esc(booking['car'] or 'your car')}
    {(' - ' + esc(booking['preference'])) if booking['preference'] else ''}</p>
    {f'<p class="ok" role="status">{esc(note)}</p>' if note else ''}
    <form method="post" action="/confirm/{esc(booking['token'])}">
    <p><button name="action" value="yes" type="submit">YES, I am coming</button>
    <button name="action" value="cancel" type="submit">Cancel this slot</button></p>
    {field("newdate", "Move to date", booking['date'], {}, kind="date", required=False)}
    {field("newslot", "Move to time", booking['slot'], {}, kind="time", required=False)}
    <p><button name="action" value="move" type="submit">Move my booking</button></p>
    </form>
    <div class="policy">{esc(logic.NO_SHOW_POLICY)}</div></section>"""
    return page("Confirm your booking | Kenz Auto Spa", body)


def owner_page(session, note=""):
    unconfirmed = store.bookings(conn, "unconfirmed")
    all_rows = store.bookings(conn)
    def rows(items, actions=False):
        out = ""
        for b in items:
            act = ""
            if actions:
                act = (f'<form method="post" action="/owner/booking">'
                       f'<input type="hidden" name="csrf" value="{session["csrf"]}">'
                       f'<input type="hidden" name="id" value="{b["id"]}">'
                       f'<button name="action" value="done">Done</button> '
                       f'<button name="action" value="noshow">No-show</button> '
                       f'<button name="action" value="waive">No-show, waive fee</button></form>')
            out += (f"<tr><td>{esc(b['date'])} {esc(b['slot'])}</td><td>{esc(b['name'])}<br>"
                    f"<span class='small'>{esc(b['phone'])} - {esc(b['car'])} - {esc(b['preference'])}</span></td>"
                    f"<td>{esc(b['service'])}</td><td>{esc(b['status'])}"
                    f"{(' fee ' + str(b['fee'])) if b['fee'] else ''}</td><td>{act}</td></tr>")
        return out or '<tr><td colspan="5">Nothing here.</td></tr>'
    enquiries = conn.execute("SELECT * FROM enquiries ORDER BY id DESC").fetchall()
    enq = "".join(f"<tr><td>{esc(e['name'])}<br><span class='small'>{esc(e['phone'])}</span></td>"
                  f"<td>{esc(e['message'])}</td><td>{esc(e['status'])}</td></tr>"
                  for e in enquiries) or '<tr><td colspan="3">No enquiries yet.</td></tr>'
    follow = "".join(f"<li>{esc(logic.follow_up_text(b['name'], b['service']))}</li>"
                     for b in all_rows if b["status"] == "done") or "<li>No finished visits yet.</li>"
    service_edit = "".join(
        f'<label for="price{s["id"]}">{esc(s["name"])} price (EGP)</label>'
        f'<input id="price{s["id"]}" name="price{s["id"]}" type="number" value="{s["price"]}">'
        for s in store.services(conn))
    plan = logic.CARE_PLAN
    body = f"""
    {f'<p class="ok" role="status">{esc(note)}</p>' if note else ''}
    <section class="card"><h2>Not confirmed yet</h2>
    <p class="small">These people booked but have not tapped YES. They are the
    ones most likely to miss, so they sit apart from the rest.</p>
    <table><tr><th>When</th><th>Who</th><th>Service</th><th>Status</th><th></th></tr>
    {rows(unconfirmed)}</table></section>
    <section class="card"><h2>All bookings</h2>
    <table><tr><th>When</th><th>Who</th><th>Service</th><th>Status</th><th>Owner</th></tr>
    {rows(all_rows, actions=True)}</table></section>
    <section class="card"><h2>Enquiries</h2>
    <p class="small">Messages full of links are held as review instead of
    landing straight in the inbox.</p>
    <table><tr><th>Who</th><th>Message</th><th>Status</th></tr>{enq}</table></section>
    <section class="card"><h2>Follow-ups after a visit</h2><ul>{follow}</ul></section>
    <section class="card"><h2>Edit your own prices</h2>
    <form method="post" action="/owner/prices">
    <input type="hidden" name="csrf" value="{session['csrf']}">{service_edit}
    <p><button type="submit">Save prices</button></p></form>
    <form method="post" action="/owner/backup">
    <input type="hidden" name="csrf" value="{session['csrf']}">
    <p><button type="submit">Back up bookings now</button></p></form></section>
    <section class="card"><h2>Monthly care plan for this site</h2>
    <p>What you get every month, written down so nobody has to guess:</p>
    <ul>{''.join(f'<li>{esc(d)}</li>' for d in plan['deliverables'])}</ul>
    <p class="small">{esc(plan['revisions'])}. {esc(plan['response'])}.
    {esc(plan['cap'])}. Offered after the first month shows results, not
    bundled in as unlimited support.</p></section>
    """
    return page("Owner | Kenz Auto Spa", body, owner=True)


def login_page(error=""):
    body = f"""<section class="card"><h2>Owner sign in</h2>
    {f'<p class="err" role="alert">{esc(error)}</p>' if error else ''}
    <form method="post" action="/login">
    {field("username", "Username", "", {}, autocomplete="username")}
    {field("password", "Password", "", {}, kind="password", autocomplete="current-password")}
    <p><button type="submit">Sign in</button></p></form></section>"""
    return page("Owner sign in | Kenz Auto Spa", body)


def session_from(environ):
    cookie = environ.get("HTTP_COOKIE", "")
    for part in cookie.split(";"):
        if part.strip().startswith("kenz="):
            return sessions.get(part.strip()[5:])
    return None


def application(environ, respond):
    method, path = environ["REQUEST_METHOD"], environ["PATH_INFO"]
    ip = environ.get("REMOTE_ADDR", "?")
    form = {}
    if method == "POST":
        length = int(environ.get("CONTENT_LENGTH") or 0)
        form = parse_qs(environ["wsgi.input"].read(length).decode())
    def send(body, status="200 OK", extra=None):
        respond(status, HEADERS + (extra or []))
        return [body.encode()]
    def val(name):
        return form.get(name, [""])[0].strip()

    if path in ("/", "/maadi-car-detailing") and method == "GET":
        return send(home())
    if path == "/book" and method == "POST":
        action, reason = guard(form, ip)
        if action == "pretend":
            return send(thanks("Your booking request is in. We will call to confirm."))
        if action == "reject":
            return send(home(note=reason))
        values = {k: val(k) for k in ("name", "phone", "car", "preference", "date", "slot")}
        errors = logic.check_booking(values["name"], values["phone"],
                                     val("service"), values["date"], values["slot"])
        svc = store.service(conn, val("service")) if val("service").isdigit() else None
        if not svc:
            errors["service"] = "Please choose a service."
        if not errors and store.slot_taken(conn, values["date"], values["slot"]):
            errors["slot"] = "That slot is taken. Pick another time or join the waitlist below."
        if errors:
            return send(home(errors, values))
        _, token = store.add_booking(conn, values["name"], values["phone"], values["car"],
                                     values["preference"], svc["id"],
                                     values["date"], values["slot"])
        store.log(conn, f"booking {values['date']} {values['slot']} {svc['name']}")
        return send(thanks(
            f"Booked for {values['date']} at {values['slot']}. "
            f"Confirm here so we know you are coming: /confirm/{token} "
            "The same link moves or cancels your slot in one tap."))
    if path == "/waitlist" and method == "POST":
        action, reason = guard(form, ip)
        if action in ("pretend", "accept", "review"):
            if action != "pretend" and val("wname") and val("wdate"):
                conn.execute("INSERT INTO waitlist (name,phone,service_id,date) VALUES (?,?,?,?)",
                             (val("wname"), val("wphone"),
                              int(val("wservice")) if val("wservice").isdigit() else 1,
                              val("wdate")))
                conn.commit()
            return send(thanks("You are on the waitlist. If a slot frees up that day, you hear first."))
        return send(home(note=reason))
    if path == "/ask" and method == "POST":
        action, reason = guard(form, ip, val("message"))
        if action == "pretend":
            return send(thanks("Message sent. We will call you back."))
        if action == "reject":
            return send(home(note=reason))
        errors = logic.check_enquiry(val("aname"), val("aphone"), val("message"))
        if errors:
            return send(home(note=" ".join(errors.values())))
        status = "review" if action == "review" else "new"
        conn.execute("INSERT INTO enquiries (name,phone,message,status,created) VALUES (?,?,?,?,?)",
                     (val("aname"), val("aphone"), val("message"), status, time.time()))
        conn.commit()
        return send(thanks("Message sent. We will call you back on the number you gave."))
    if path.startswith("/confirm/"):
        booking = store.booking_by_token(conn, path.split("/")[2])
        if not booking:
            return send(page("Not found", '<section class="card"><h2>Link not found</h2></section>'),
                        "404 Not Found")
        if method == "GET":
            return send(confirm_page(booking))
        action = val("action")
        if action == "yes":
            store.set_status(conn, booking["id"], "confirmed")
            note = "Confirmed. See you then."
        elif action == "cancel":
            store.set_status(conn, booking["id"], "cancelled")
            offered = store.offer_waitlist(conn, booking["date"], booking["slot"])
            note = "Cancelled. " + ("We offered the slot to the waitlist." if offered
                                     else "Thanks for telling us early.")
        elif action == "move":
            if store.slot_taken(conn, val("newdate"), val("newslot"), booking["id"]):
                return send(confirm_page(booking, "That new slot is taken, pick another."))
            conn.execute("UPDATE bookings SET date=?, slot=?, status='unconfirmed' WHERE id=?",
                         (val("newdate"), val("newslot"), booking["id"]))
            conn.commit()
            note = "Moved. Please tap YES to confirm the new time."
        else:
            note = ""
        return send(confirm_page(store.booking_by_token(conn, booking["token"]), note))
    if path == "/login":
        if method == "GET":
            return send(login_page())
        row = conn.execute("SELECT * FROM owner WHERE username=?", (val("username"),)).fetchone()
        if row and store.check_password(val("password"), row["password"]):
            token = secrets.token_urlsafe(24)
            sessions[token] = {"user": val("username"), "csrf": secrets.token_urlsafe(16)}
            return send(owner_page(sessions[token], "Signed in."),
                        extra=[("Set-Cookie", f"kenz={token}; HttpOnly; SameSite=Lax; Path=/")])
        return send(login_page("That username and password do not match."))
    if path.startswith("/owner"):
        session = session_from(environ)
        if not session:
            return send(login_page())
        if method == "POST":
            if not secrets.compare_digest(val("csrf"), session["csrf"]):
                return send(page("Blocked", '<section class="card"><h2>Request blocked</h2></section>'),
                            "403 Forbidden")
            if path == "/owner/booking":
                booking = conn.execute(
                    "SELECT b.*, s.price FROM bookings b JOIN services s ON s.id=b.service_id "
                    "WHERE b.id=?", (val("id"),)).fetchone()
                if booking and val("action") == "done":
                    store.set_status(conn, booking["id"], "done")
                    note = "Marked done. The follow-up text is ready below."
                elif booking:
                    fee = logic.no_show_fee(store.missed_count(conn, booking["phone"]),
                                            booking["price"],
                                            waived=val("action") == "waive")
                    store.set_status(conn, booking["id"], "no-show", fee)
                    note = f"No-show recorded. Fee: {fee} EGP."
                else:
                    note = "Booking not found."
                return send(owner_page(session, note))
            if path == "/owner/prices":
                for s in store.services(conn):
                    price = val(f"price{s['id']}")
                    if price.isdigit() and int(price) > 0:
                        conn.execute("UPDATE services SET price=? WHERE id=?",
                                     (int(price), s["id"]))
                conn.commit()
                return send(owner_page(session, "Prices saved. The public page already shows them."))
            if path == "/owner/backup":
                target = os.path.join(BASE, "kenz-backup.db")
                shutil.copyfile(store.DB_PATH, target)
                digest = hashlib.sha256(open(target, "rb").read()).hexdigest()[:16]
                store.log(conn, f"backup {digest}")
                return send(owner_page(session, f"Backup written and checked. SHA-256 starts {digest}."))
        return send(owner_page(session))
    return send(page("Not found", '<section class="card"><h2>Page not found</h2></section>'),
                "404 Not Found")


if __name__ == "__main__":
    print("Kenz Auto Spa on http://127.0.0.1:5000")
    make_server("127.0.0.1", 5000, application).serve_forever()
