from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from database import get_db
from models import User, Seat, CheckInSession
from schemas import CheckInRequest, CheckOutRequest, CheckInStatus
from auth import get_current_user
from services.checkin import (
    get_active_session,
    get_seat_occupant,
    get_remaining_cooldown,
    perform_check_in,
    perform_check_out,
    perform_switch_seat,
    perform_start_leave,
    perform_return_leave,
    get_leave_duration_minutes,
    CheckInError,
)
from datetime import datetime

router = APIRouter(prefix="/api", tags=["checkin"])


@router.post("/checkin")
def check_in(
    request: CheckInRequest,
    req: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    seat = db.query(Seat).filter(Seat.token == request.seat_token).first()
    if not seat:
        raise HTTPException(status_code=404, detail="Seat not found")

    ip_address = req.client.host
    active = get_active_session(db, current_user.id)

    try:
        if active and active.seat_id == seat.id:
            if active.is_on_leave:
                session = perform_return_leave(db, current_user)
                return {"message": "Returned from leave", "seat_name": seat.name, "action": "return_leave"}
            elif active.total_leave_minutes and active.total_leave_minutes > 0:
                # Already returned from leave — checkout
                session = perform_check_out(db, current_user, seat.id)
                raw = int((session.check_out_time - session.check_in_time).total_seconds() / 60)
                duration = max(0, raw - (session.total_leave_minutes or 0))
                return {"message": "Checked out", "seat_name": seat.name, "duration_minutes": duration, "action": "checkout"}
            else:
                session = perform_start_leave(db, current_user)
                return {"message": "Started temporary leave", "seat_name": seat.name, "action": "start_leave"}
        elif active:
            session = perform_switch_seat(db, current_user, seat, ip_address)
            return {"message": "Switched seat", "seat_name": seat.name}
        else:
            session = perform_check_in(db, current_user, seat, ip_address)
            return {"message": "Checked in", "seat_name": seat.name}
    except CheckInError as e:
        error_map = {
            "already_checked_in": (400, "You are already checked in"),
            "not_assigned_fixed_seat": (403, f"This seat is reserved for another user"),
            "user_has_fixed_seat": (403, f"You have a fixed seat, please check in there"),
            "seat_occupied": (409, "Seat is occupied"),
            "cooldown_active": (429, f"Cooldown active, please wait {get_remaining_cooldown(db, current_user.id)} seconds"),
            "already_at_this_seat": (400, "You are already at this seat"),
            "already_on_leave": (400, "You are already on leave"),
            "not_on_leave": (400, "You are not on leave"),
        }
        code, msg = error_map.get(str(e), (400, str(e)))
        raise HTTPException(status_code=code, detail=msg)


@router.post("/checkout")
def check_out(
    request: CheckOutRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        session = perform_check_out(db, current_user, request.seat_id)
        raw = int((session.check_out_time - session.check_in_time).total_seconds() / 60)
        duration = max(0, raw - (session.total_leave_minutes or 0))
        return {"message": "Checked out", "duration_minutes": duration}
    except CheckInError as e:
        error_map = {
            "not_checked_in": (400, "You are not checked in"),
            "wrong_seat": (400, "You are not checked into this seat"),
            "cooldown_active": (429, f"Cooldown active, please wait {get_remaining_cooldown(db, current_user.id)} seconds"),
        }
        code, msg = error_map.get(str(e), (400, str(e)))
        raise HTTPException(status_code=code, detail=msg)


@router.get("/checkin/status", response_model=CheckInStatus)
def checkin_status(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from config import TEMPORARY_LEAVE_MINUTES

    active = get_active_session(db, current_user.id)
    if not active:
        today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        today_sessions = db.query(CheckInSession).filter(
            CheckInSession.user_id == current_user.id,
            CheckInSession.check_in_time >= today_start,
            CheckInSession.is_auto_checkout == False,
        ).all()
        total = 0
        for s in today_sessions:
            if s.check_out_time:
                raw = int((s.check_out_time - s.check_in_time).total_seconds() / 60)
                total += max(0, raw - (s.total_leave_minutes or 0))
        return CheckInStatus(is_checked_in=False, today_total_minutes=total)

    seat = db.query(Seat).filter(Seat.id == active.seat_id).first()

    now = datetime.utcnow()
    raw_elapsed = int((now - active.check_in_time).total_seconds() / 60)
    leave_mins = get_leave_duration_minutes(active)
    elapsed = max(0, raw_elapsed - leave_mins)

    leave_remaining = None
    if active.is_on_leave and active.leave_start_time:
        leave_elapsed = int((now - active.leave_start_time).total_seconds() / 60)
        leave_remaining = max(0, TEMPORARY_LEAVE_MINUTES - leave_elapsed)

    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    today_sessions = db.query(CheckInSession).filter(
        CheckInSession.user_id == current_user.id,
        CheckInSession.check_in_time >= today_start,
        CheckInSession.is_auto_checkout == False,
        CheckInSession.id != active.id,
    ).all()
    total = 0
    for s in today_sessions:
        if s.check_out_time:
            raw = int((s.check_out_time - s.check_in_time).total_seconds() / 60)
            total += max(0, raw - (s.total_leave_minutes or 0))

    return CheckInStatus(
        is_checked_in=True,
        seat_id=active.seat_id,
        seat_name=seat.name,
        check_in_time=active.check_in_time,
        elapsed_minutes=elapsed,
        today_total_minutes=total + elapsed,
        is_on_leave=active.is_on_leave,
        leave_start_time=active.leave_start_time,
        leave_remaining_minutes=leave_remaining,
    )
