from datetime import date, datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from database import get_db
from models import User, AttendanceRecord, CheckInSession, Seat
from schemas import AttendanceRecordOut, LeaderboardEntry
from auth import get_current_user, require_admin
from services.attendance import get_user_attendance, get_leaderboard
from utils import local_today

router = APIRouter(prefix="/api/attendance", tags=["attendance"])


@router.get("/my", response_model=list[AttendanceRecordOut])
def my_attendance(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    today = local_today()
    start = today.replace(day=1)
    return get_user_attendance(db, current_user.id, start, today)


@router.get("/my/detail")
def my_attendance_detail(
    date: date = Query(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    day_start = datetime.combine(date, datetime.min.time())
    day_end = day_start + timedelta(days=1)

    sessions = db.query(CheckInSession).filter(
        CheckInSession.user_id == current_user.id,
        CheckInSession.check_in_time >= day_start,
        CheckInSession.check_in_time < day_end,
    ).order_by(CheckInSession.check_in_time).all()

    result = []
    for s in sessions:
        seat = db.query(Seat).filter(Seat.id == s.seat_id).first()
        duration = None
        if s.check_out_time:
            duration = int((s.check_out_time - s.check_in_time).total_seconds() / 60)
        result.append({
            "id": s.id,
            "seat_name": seat.name if seat else "未知",
            "check_in_time": s.check_in_time,
            "check_out_time": s.check_out_time,
            "is_auto_checkout": s.is_auto_checkout,
            "duration_minutes": duration,
        })

    return result


@router.get("/leaderboard", response_model=list[LeaderboardEntry])
def leaderboard(
    period: str = Query(..., pattern="^(week|month)$"),
    db: Session = Depends(get_db),
):
    results = get_leaderboard(db, period)
    return [
        LeaderboardEntry(rank=i + 1, **entry)
        for i, entry in enumerate(results)
    ]
