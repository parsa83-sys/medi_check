"""SMTP outbox with leases and retries. Run one worker; SMTP delivery is at least once."""

import os, time, smtplib, ssl
from email.message import EmailMessage
from sqlalchemy import select, update, or_
from .models import DB, Outbox, User, Notification, Result
from .services import accessible


def deliver_once():
    host = os.getenv("SMTP_HOST")
    if not host:
        return 0
    now = int(time.time())
    with DB() as db:
        ids = list(
            db.scalars(
                select(Outbox.id)
                .where(
                    Outbox.status.in_(["pending", "failed", "sending"]),
                    Outbox.attempts < 5,
                    Outbox.next_attempt <= now,
                )
                .limit(20)
            )
        )
    sent = 0
    for jid in ids:
        with DB.begin() as db:
            claimed = db.execute(
                update(Outbox)
                .where(
                    Outbox.id == jid,
                    Outbox.status.in_(["pending", "failed", "sending"]),
                    Outbox.next_attempt <= now,
                )
                .values(
                    status="sending",
                    next_attempt=now + 120,
                    attempts=Outbox.attempts + 1,
                )
            ).rowcount
            if not claimed:
                continue
            job = db.get(Outbox, jid)
            u = db.get(User, job.user)
            n = db.get(Notification, jid)
            if (
                not u
                or not n
                or not u.active
                or not u.email
                or not accessible(db, {"id": u.id, "role": u.role}, n.patient)
            ):
                job.status = "skipped"
                continue
            address = u.email
            attempt = job.attempts
        status = "sent"
        error = ""
        try:
            msg = EmailMessage()
            msg["From"] = os.environ["SMTP_FROM"]
            msg["To"] = address
            msg["Subject"] = "MediCheck portal update"
            msg["Message-ID"] = "<" + jid.replace(":", "-") + "@medicheck.local>"
            msg.set_content(
                "An update is available in your secure portal. Sign in to view it.\n"
                + os.environ["PUBLIC_ORIGIN"]
            )
            with smtplib.SMTP(
                host, int(os.getenv("SMTP_PORT", "587")), timeout=15
            ) as smtp:
                smtp.starttls(context=ssl.create_default_context())
                if os.getenv("SMTP_USERNAME"):
                    smtp.login(os.environ["SMTP_USERNAME"], os.environ["SMTP_PASSWORD"])
                smtp.send_message(msg)
            sent += 1
        except Exception as exc:
            status = "failed"
            error = type(exc).__name__
        with DB.begin() as db:
            db.execute(
                update(Outbox)
                .where(Outbox.id == jid)
                .values(
                    status=status,
                    error=error,
                    next_attempt=int(time.time()) + 60 * (2**attempt),
                )
            )
    return sent


if __name__ == "__main__":
    while True:
        deliver_once()
        time.sleep(15)
