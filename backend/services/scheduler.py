from datetime import datetime, date, timedelta
from apscheduler.schedulers.background import BackgroundScheduler
from database import SessionLocal
from models import CheckInSession
import models
from services.attendance import calculate_daily_attendance, apply_weekend_rule
from utils import local_today


def auto_checkout_job():
    db = SessionLocal()
    try:
        now = datetime.utcnow()
        active_sessions = db.query(CheckInSession).filter(
            CheckInSession.check_out_time.is_(None),
        ).all()

        for session in active_sessions:
            # If on leave, accumulate leave time before auto-checkout
            if session.is_on_leave and session.leave_start_time:
                leave_mins = int((now - session.leave_start_time).total_seconds() / 60)
                session.total_leave_minutes = (session.total_leave_minutes or 0) + leave_mins
                session.is_on_leave = False
                session.leave_start_time = None
            session.check_out_time = now
            session.is_auto_checkout = True

        db.commit()
        print(f"Auto checkout: {len(active_sessions)} sessions")
    finally:
        db.close()


def check_temporary_leave_timeout():
    from config import TEMPORARY_LEAVE_MINUTES
    db = SessionLocal()
    try:
        now = datetime.utcnow()
        leave_sessions = db.query(CheckInSession).filter(
            CheckInSession.check_out_time.is_(None),
            CheckInSession.is_on_leave == True,
        ).all()

        count = 0
        for session in leave_sessions:
            if session.leave_start_time:
                elapsed = (now - session.leave_start_time).total_seconds() / 60
                if elapsed >= TEMPORARY_LEAVE_MINUTES:
                    # Accumulate leave time (punitive: entire session is lost)
                    leave_mins = int((now - session.leave_start_time).total_seconds() / 60)
                    session.total_leave_minutes = (session.total_leave_minutes or 0) + leave_mins
                    session.check_out_time = now
                    session.is_auto_checkout = True
                    session.is_on_leave = False
                    session.leave_start_time = None
                    cooldown = db.query(models.Cooldown).filter(
                        models.Cooldown.user_id == session.user_id
                    ).first()
                    if cooldown:
                        db.delete(cooldown)
                    count += 1

        db.commit()
        if count:
            print(f"Leave timeout: auto-checked out {count} sessions")
    finally:
        db.close()


def calculate_attendance_job():
    db = SessionLocal()
    try:
        yesterday = local_today() - timedelta(days=1)
        calculate_daily_attendance(db, yesterday)

        if yesterday.weekday() == 6:  # Sunday
            saturday = yesterday - timedelta(days=1)
            apply_weekend_rule(db, saturday, yesterday)

        print(f"Attendance calculated for {yesterday}")
    finally:
        db.close()


def start_scheduler():
    scheduler = BackgroundScheduler()
    scheduler.add_job(auto_checkout_job, "cron", hour=0, minute=0)
    scheduler.add_job(calculate_attendance_job, "cron", hour=0, minute=5)
    scheduler.add_job(check_temporary_leave_timeout, "interval", minutes=1)
    scheduler.start()
    return scheduler
