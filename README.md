# Kenz Auto Spa - Local Booking & Customer Retention

A car detailing studio in Maadi was losing slots two ways: people booked
and never showed, and the contact form filled with bot spam. This site
fixes both, and it is built so nearby customers can actually find it.

![Kenz Auto Spa](screenshot.png)

## What it does

- Booking page that states the no-show policy before anyone books:
  first miss a warning, second a small fee, third the full fee, with
  room for the owner to waive an emergency.
- Every booking gets one link: tap YES to confirm, or move or cancel
  in one tap. Unconfirmed bookings sit apart in the owner view, because
  those are the people most likely to miss.
- A waitlist. When a slot frees up, the first person waiting that day
  gets offered it instead of the time going to waste.
- Customer car and preferences are remembered, and finished visits get
  a personal follow-up text that asks for a Google review while the
  customer is still happy.
- Form spam stopped in layers: a honeypot field hidden from people and
  screen readers, a three-second time trap, five submissions per IP per
  hour, and link-heavy messages held for review. A filled honeypot gets
  a fake success so the bot learns nothing. The site never emails an
  address typed into a form.
- Local search basics done properly: the same name, address and phone
  on the page, in the footer and in the LocalBusiness schema, Maadi and
  the service in the title and URL, opening hours, FAQs, a maps link,
  and a review link.
- Forms a screen reader can use: real labels tied to fields, errors as
  text linked to the field, required said in words, never colour alone.
- Owner sign-in with hashed passwords, CSRF checks, security headers,
  parameterised SQL, prices the owner edits himself, and a one-click
  backup with a SHA-256 check.

## Monthly care plan (offered after the first month)

Security check, verified backup, service and FAQ updates, local
profile and review check, and a short monthly report. Two rounds of
small content changes, reply within one working day, up to three hours
a month. Extra work is quoted before it starts. No unlimited support
promises.

## Run it

    python3 app.py

Open http://127.0.0.1:5000 - owner demo: `owner` / `kenz-owner-demo`
(demo data only, change it before any real use).

Python standard library and SQLite only. No dependencies to install,
pages stay fast on a phone, and the code is split into logic, store
and app so it is easy to read and change.

## Tests

    python3 -m pytest tests/ -q
