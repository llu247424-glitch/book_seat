import csv
from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from database import get_db
from models import User, Seat, CheckInSession, AttendanceRecord, Cooldown, AttendanceGroup, GroupMember
from schemas import (
    UserCreate, UserUpdate, UserOut, SeatCreate, SeatUpdate, SeatOut,
    AttendanceRecordOut, ImportResult, AttendanceGroupCreate,
    AttendanceGroupUpdate, AttendanceGroupOut, GroupMemberAdd,
)
from auth import hash_password, require_admin, require_superadmin
from config import BASE_URL
from datetime import datetime, date
from utils import local_today
import io
import qrcode

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/users", response_model=list[UserOut])
def list_users(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return db.query(User).all()


@router.post("/users", response_model=UserOut, status_code=201)
def create_user(request: UserCreate, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    if db.query(User).filter(User.username == request.username).first():
        raise HTTPException(status_code=400, detail="Username already exists")
    user = User(
        username=request.username,
        name=request.name,
        password_hash=hash_password(request.password),
        role="user",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.put("/users/{user_id}", response_model=UserOut)
def update_user(user_id: int, request: UserUpdate, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if request.name is not None:
        user.name = request.name
    if request.role is not None:
        raise HTTPException(status_code=400, detail="请使用专用角色修改接口")
    db.commit()
    db.refresh(user)
    return user


@router.delete("/users/{user_id}")
def delete_user(user_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.id == admin.id:
        raise HTTPException(status_code=400, detail="Cannot delete yourself")
    db.delete(user)
    db.commit()
    return {"message": "User deleted"}


@router.post("/users/{user_id}/reset-password")
def reset_password(user_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.password_hash = hash_password("123456")
    db.commit()
    return {"message": "Password reset to 123456"}


@router.post("/users/import", response_model=ImportResult)
def import_users(file: UploadFile = File(...), admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    content = file.file.read()

    # Fix 1: File size limit (2 MB)
    if len(content) > 2 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="文件大小不能超过 2MB")

    # Fix 2: Handle encoding errors
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="文件编码错误，请使用 UTF-8 编码的 CSV 文件")

    reader = csv.DictReader(text.splitlines())

    if not reader.fieldnames or set(reader.fieldnames) != {"username", "name", "password"}:
        raise HTTPException(status_code=400, detail="CSV 表头必须为: username,name,password")

    total = 0
    success = 0
    skipped = []
    errors = []
    seen_usernames = set()  # Fix 3: Track seen usernames within batch

    for i, row in enumerate(reader, start=2):
        total += 1
        username = row.get("username", "").strip()
        name = row.get("name", "").strip()
        password = row.get("password", "").strip()

        if not username or not name or not password:
            errors.append(f"第 {i} 行：字段不能为空")
            continue

        # Fix 3: Check both DB and in-batch duplicates
        if username in seen_usernames or db.query(User).filter(User.username == username).first():
            skipped.append(username)
            continue

        seen_usernames.add(username)
        user = User(
            username=username,
            name=name,
            password_hash=hash_password(password),
            role="user",
        )
        db.add(user)
        success += 1

    db.commit()
    return ImportResult(
        total=total,
        success=success,
        skipped=len(skipped),
        skipped_users=skipped,
        errors=errors,
    )


@router.put("/users/{user_id}/role")
def change_user_role(
    user_id: int,
    role: str = Query(...),
    admin: User = Depends(require_superadmin),
    db: Session = Depends(get_db),
):
    if role not in ("user", "teacher", "admin", "superadmin"):
        raise HTTPException(status_code=400, detail="Invalid role")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.id == admin.id:
        raise HTTPException(status_code=400, detail="Cannot change your own role")
    old_role = user.role
    user.role = role

    if role == "teacher":
        membership = db.query(GroupMember).filter(GroupMember.student_id == user.id).first()
        if membership:
            db.delete(membership)
        group = db.query(AttendanceGroup).filter(AttendanceGroup.teacher_id == user.id).first()
        if not group:
            db.add(AttendanceGroup(name=f"{user.name}的出勤组", teacher_id=user.id))
    elif old_role == "teacher":
        group = db.query(AttendanceGroup).filter(AttendanceGroup.teacher_id == user.id).first()
        if group:
            db.delete(group)
    db.commit()
    return {"message": f"Role changed to {role}"}


def _group_out(group: AttendanceGroup) -> AttendanceGroupOut:
    return AttendanceGroupOut(
        id=group.id,
        name=group.name,
        teacher_id=group.teacher_id,
        teacher_name=group.teacher.name,
        member_count=len(group.members),
    )


@router.get("/groups", response_model=list[AttendanceGroupOut])
def list_groups(admin: User = Depends(require_superadmin), db: Session = Depends(get_db)):
    groups = db.query(AttendanceGroup).order_by(AttendanceGroup.name).all()
    return [_group_out(group) for group in groups]


@router.get("/unassigned-students", response_model=list[UserOut])
def list_unassigned_students(
    admin: User = Depends(require_superadmin),
    db: Session = Depends(get_db),
):
    assigned_ids = db.query(GroupMember.student_id)
    return db.query(User).filter(
        User.role == "user",
        ~User.id.in_(assigned_ids),
    ).order_by(User.name, User.username).all()


@router.post("/groups", response_model=AttendanceGroupOut, status_code=201)
def create_group(
    request: AttendanceGroupCreate,
    admin: User = Depends(require_superadmin),
    db: Session = Depends(get_db),
):
    teacher = db.query(User).filter(User.id == request.teacher_id, User.role == "teacher").first()
    if not teacher:
        raise HTTPException(status_code=400, detail="Teacher not found")
    if db.query(AttendanceGroup).filter(AttendanceGroup.teacher_id == teacher.id).first():
        raise HTTPException(status_code=400, detail="该老师已经有出勤组")
    group = AttendanceGroup(name=request.name.strip(), teacher_id=teacher.id)
    db.add(group)
    db.commit()
    db.refresh(group)
    return _group_out(group)


@router.put("/groups/{group_id}", response_model=AttendanceGroupOut)
def update_group(
    group_id: int,
    request: AttendanceGroupUpdate,
    admin: User = Depends(require_superadmin),
    db: Session = Depends(get_db),
):
    group = db.query(AttendanceGroup).filter(AttendanceGroup.id == group_id).first()
    if not group:
        raise HTTPException(status_code=404, detail="Group not found")
    if request.name is not None:
        group.name = request.name.strip()
    if request.teacher_id is not None and request.teacher_id != group.teacher_id:
        teacher = db.query(User).filter(User.id == request.teacher_id, User.role == "teacher").first()
        if not teacher:
            raise HTTPException(status_code=400, detail="Teacher not found")
        if db.query(AttendanceGroup).filter(AttendanceGroup.teacher_id == teacher.id).first():
            raise HTTPException(status_code=400, detail="该老师已经有出勤组")
        group.teacher_id = teacher.id
    db.commit()
    db.refresh(group)
    return _group_out(group)


@router.delete("/groups/{group_id}")
def delete_group(group_id: int, admin: User = Depends(require_superadmin), db: Session = Depends(get_db)):
    group = db.query(AttendanceGroup).filter(AttendanceGroup.id == group_id).first()
    if not group:
        raise HTTPException(status_code=404, detail="Group not found")
    db.delete(group)
    db.commit()
    return {"message": "出勤组已删除，学生账号和历史出勤已保留"}


@router.get("/groups/{group_id}/students", response_model=list[UserOut])
def list_group_students(
    group_id: int,
    admin: User = Depends(require_superadmin),
    db: Session = Depends(get_db),
):
    if not db.query(AttendanceGroup).filter(AttendanceGroup.id == group_id).first():
        raise HTTPException(status_code=404, detail="Group not found")
    return (
        db.query(User)
        .join(GroupMember, GroupMember.student_id == User.id)
        .filter(GroupMember.group_id == group_id, User.role == "user")
        .order_by(User.name, User.username)
        .all()
    )


@router.post("/groups/{group_id}/students")
def add_group_student(
    group_id: int,
    request: GroupMemberAdd,
    admin: User = Depends(require_superadmin),
    db: Session = Depends(get_db),
):
    group = db.query(AttendanceGroup).filter(AttendanceGroup.id == group_id).first()
    if not group:
        raise HTTPException(status_code=404, detail="Group not found")
    student = db.query(User).filter(User.id == request.student_id, User.role == "user").first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    if db.query(GroupMember).filter(GroupMember.student_id == student.id).first():
        raise HTTPException(status_code=400, detail="该学生已经属于其他出勤组")
    db.add(GroupMember(group_id=group.id, student_id=student.id))
    db.commit()
    return {"message": f"已将 {student.name} 加入 {group.name}"}


@router.delete("/groups/{group_id}/students/{student_id}")
def remove_group_student(
    group_id: int,
    student_id: int,
    admin: User = Depends(require_superadmin),
    db: Session = Depends(get_db),
):
    membership = db.query(GroupMember).filter(
        GroupMember.group_id == group_id,
        GroupMember.student_id == student_id,
    ).first()
    if not membership:
        raise HTTPException(status_code=404, detail="Membership not found")
    db.delete(membership)
    db.commit()
    return {"message": "学生已移出出勤组，账号和历史出勤已保留"}


@router.get("/seats", response_model=list[SeatOut])
def list_seats_admin(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    seats = db.query(Seat).all()
    result = []
    for seat in seats:
        assigned_user = db.query(User).filter(User.id == seat.assigned_user_id).first() if seat.assigned_user_id else None
        active_session = db.query(CheckInSession).filter(
            CheckInSession.seat_id == seat.id,
            CheckInSession.check_out_time.is_(None),
        ).first()
        occupant = db.query(User).filter(User.id == active_session.user_id).first() if active_session else None
        result.append(SeatOut(
            id=seat.id,
            name=seat.name,
            seat_type=seat.seat_type,
            token=seat.token,
            assigned_user_id=seat.assigned_user_id,
            assigned_user_name=assigned_user.name if assigned_user else None,
            is_occupied=active_session is not None,
            occupant_name=occupant.name if occupant else None,
            occupant_user_id=occupant.id if occupant else None,
        ))
    return result


@router.post("/seats", response_model=SeatOut, status_code=201)
def create_seat(request: SeatCreate, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    import secrets
    token = secrets.token_urlsafe(32)
    seat = Seat(
        name=request.name,
        seat_type=request.seat_type,
        token=token,
        assigned_user_id=request.assigned_user_id,
    )
    db.add(seat)
    db.commit()
    db.refresh(seat)
    assigned_user = db.query(User).filter(User.id == seat.assigned_user_id).first() if seat.assigned_user_id else None
    return SeatOut(
        id=seat.id,
        name=seat.name,
        seat_type=seat.seat_type,
        token=seat.token,
        assigned_user_id=seat.assigned_user_id,
        assigned_user_name=assigned_user.name if assigned_user else None,
    )


@router.put("/seats/{seat_id}", response_model=SeatOut)
def update_seat(seat_id: int, request: SeatUpdate, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    seat = db.query(Seat).filter(Seat.id == seat_id).first()
    if not seat:
        raise HTTPException(status_code=404, detail="Seat not found")
    if request.name is not None:
        seat.name = request.name
    if request.seat_type is not None:
        seat.seat_type = request.seat_type
    if request.assigned_user_id is not None:
        seat.assigned_user_id = request.assigned_user_id
    db.commit()
    db.refresh(seat)
    assigned_user = db.query(User).filter(User.id == seat.assigned_user_id).first() if seat.assigned_user_id else None
    return SeatOut(
        id=seat.id,
        name=seat.name,
        seat_type=seat.seat_type,
        token=seat.token,
        assigned_user_id=seat.assigned_user_id,
        assigned_user_name=assigned_user.name if assigned_user else None,
    )


@router.delete("/seats/{seat_id}")
def delete_seat(seat_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    seat = db.query(Seat).filter(Seat.id == seat_id).first()
    if not seat:
        raise HTTPException(status_code=404, detail="Seat not found")
    active = db.query(CheckInSession).filter(
        CheckInSession.seat_id == seat_id,
        CheckInSession.check_out_time.is_(None),
    ).first()
    if active:
        raise HTTPException(status_code=400, detail="Seat is currently occupied")
    db.delete(seat)
    db.commit()
    return {"message": "Seat deleted"}


@router.post("/seats/{seat_id}/refresh-token", response_model=SeatOut)
def refresh_seat_token(seat_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    import secrets
    seat = db.query(Seat).filter(Seat.id == seat_id).first()
    if not seat:
        raise HTTPException(status_code=404, detail="Seat not found")
    seat.token = secrets.token_urlsafe(32)
    db.commit()
    db.refresh(seat)
    assigned_user = db.query(User).filter(User.id == seat.assigned_user_id).first() if seat.assigned_user_id else None
    return SeatOut(
        id=seat.id,
        name=seat.name,
        seat_type=seat.seat_type,
        token=seat.token,
        assigned_user_id=seat.assigned_user_id,
        assigned_user_name=assigned_user.name if assigned_user else None,
    )


@router.post("/seats/refresh-all-tokens", response_model=list[SeatOut])
def refresh_all_tokens(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    import secrets
    seats = db.query(Seat).all()
    for seat in seats:
        seat.token = secrets.token_urlsafe(32)
    db.commit()
    # Return updated list
    result = []
    for seat in seats:
        db.refresh(seat)
        assigned_user = db.query(User).filter(User.id == seat.assigned_user_id).first() if seat.assigned_user_id else None
        active_session = db.query(CheckInSession).filter(
            CheckInSession.seat_id == seat.id,
            CheckInSession.check_out_time.is_(None),
        ).first()
        occupant = db.query(User).filter(User.id == active_session.user_id).first() if active_session else None
        result.append(SeatOut(
            id=seat.id,
            name=seat.name,
            seat_type=seat.seat_type,
            token=seat.token,
            assigned_user_id=seat.assigned_user_id,
            assigned_user_name=assigned_user.name if assigned_user else None,
            is_occupied=active_session is not None,
            occupant_name=occupant.name if occupant else None,
            occupant_user_id=occupant.id if occupant else None,
        ))
    return result


@router.post("/force-checkout/{user_id}")
def force_checkout(user_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    active = db.query(CheckInSession).filter(
        CheckInSession.user_id == user_id,
        CheckInSession.check_out_time.is_(None),
    ).first()
    if not active:
        raise HTTPException(status_code=400, detail="User is not checked in")
    active.check_out_time = datetime.utcnow()
    db.commit()
    return {"message": f"Force checked out {user.name}"}


@router.post("/cancel-checkin/{user_id}")
def cancel_checkin(user_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    active = db.query(CheckInSession).filter(
        CheckInSession.user_id == user_id,
        CheckInSession.check_out_time.is_(None),
    ).first()
    if not active:
        raise HTTPException(status_code=404, detail="该用户当前没有签到")
    # Delete the session so time is not recorded
    db.delete(active)
    # Clear cooldown so user can check in again immediately
    cooldown = db.query(Cooldown).filter(Cooldown.user_id == user_id).first()
    if cooldown:
        db.delete(cooldown)
    db.commit()
    return {"message": f"已取消 {user.name} 的签到"}


@router.delete("/attendance/clear")
def clear_attendance(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    attendance_count = db.query(AttendanceRecord).delete()
    session_count = db.query(CheckInSession).delete()
    cooldown_count = db.query(Cooldown).delete()
    db.commit()
    return {
        "message": f"已清空 {attendance_count} 条出勤记录、{session_count} 条签到记录",
        "attendance_count": attendance_count,
        "session_count": session_count,
    }


@router.get("/attendance/seat-history")
def seat_history(
    seat_id: int = Query(...),
    limit: int = Query(default=50, ge=1, le=500),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    seat = db.query(Seat).filter(Seat.id == seat_id).first()
    if not seat:
        raise HTTPException(status_code=404, detail="Seat not found")

    sessions = db.query(CheckInSession).filter(
        CheckInSession.seat_id == seat_id,
    ).order_by(CheckInSession.check_in_time.desc()).limit(limit).all()

    result = []
    for s in sessions:
        user = db.query(User).filter(User.id == s.user_id).first()
        duration = None
        if s.check_out_time:
            duration = int((s.check_out_time - s.check_in_time).total_seconds() / 60)
        result.append({
            "user_name": user.name if user else "未知",
            "check_in_time": s.check_in_time,
            "check_out_time": s.check_out_time,
            "is_auto_checkout": s.is_auto_checkout,
            "duration_minutes": duration,
        })

    return {"seat_name": seat.name, "sessions": result}


@router.get("/attendance/user-history")
def user_history(
    user_id: int = Query(...),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    records = db.query(AttendanceRecord).filter(
        AttendanceRecord.user_id == user_id,
    ).all()
    total_valid = sum(1 for r in records if r.is_valid) + sum(r.bonus for r in records)
    total_minutes = sum(r.total_minutes for r in records)

    sessions = db.query(CheckInSession).filter(
        CheckInSession.user_id == user_id,
    ).order_by(CheckInSession.check_in_time.desc()).all()

    session_list = []
    for s in sessions:
        seat = db.query(Seat).filter(Seat.id == s.seat_id).first()
        duration = None
        if s.check_out_time:
            duration = int((s.check_out_time - s.check_in_time).total_seconds() / 60)
        session_list.append({
            "seat_name": seat.name if seat else "未知",
            "check_in_time": s.check_in_time,
            "check_out_time": s.check_out_time,
            "is_auto_checkout": s.is_auto_checkout,
            "duration_minutes": duration,
        })

    return {
        "user_name": user.name,
        "summary": {"total_valid_days": total_valid, "total_minutes": total_minutes},
        "sessions": session_list,
    }


@router.get("/attendance")
def admin_attendance(
    start_date: date = Query(default=None),
    end_date: date = Query(default=None),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    if not start_date:
        start_date = local_today().replace(day=1)
    if not end_date:
        end_date = local_today()

    users = db.query(User).filter(User.role == "user").all()
    result = []
    for user in users:
        records = db.query(AttendanceRecord).filter(
            AttendanceRecord.user_id == user.id,
            AttendanceRecord.date >= start_date,
            AttendanceRecord.date <= end_date,
        ).order_by(AttendanceRecord.date).all()

        result.append({
            "user_id": user.id,
            "username": user.username,
            "name": user.name,
            "records": records,
            "total_valid": sum(1 for r in records if r.is_valid) + sum(r.bonus for r in records),
            "total_minutes": sum(r.total_minutes for r in records),
        })
    return result


@router.get("/seats/{seat_id}/qrcode")
def get_seat_qrcode(seat_id: int, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    from PIL import Image, ImageDraw, ImageFont

    seat = db.query(Seat).filter(Seat.id == seat_id).first()
    if not seat:
        raise HTTPException(status_code=404, detail="Seat not found")

    # 优先使用环境变量，否则从请求头自动检测（支持反向代理）
    if BASE_URL != "http://localhost:5173":
        base_url = BASE_URL
    else:
        # 支持反向代理的 X-Forwarded-* 头
        scheme = request.headers.get("x-forwarded-proto", request.url.scheme)
        host = request.headers.get("x-forwarded-host", request.headers.get("host", "localhost"))
        base_url = f"{scheme}://{host}"
    url = f"{base_url}/checkin?token={seat.token}"
    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(url)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="black", back_color="white").convert("RGB")

    # Create canvas: QR code + space for text below
    qr_w, qr_h = qr_img.size
    text_height = 60
    canvas = Image.new("RGB", (qr_w, qr_h + text_height), "white")
    canvas.paste(qr_img, (0, 0))

    # Draw seat name centered below QR code
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default(size=48)
    bbox = draw.textbbox((0, 0), seat.name, font=font)
    text_w = bbox[2] - bbox[0]
    text_x = (qr_w - text_w) // 2
    text_y = qr_h + 8
    draw.text((text_x, text_y), seat.name, fill="black", font=font)

    buf = io.BytesIO()
    canvas.save(buf, format="PNG")
    buf.seek(0)
    return StreamingResponse(buf, media_type="image/png")


@router.get("/seats/qrcode-batch")
def batch_qrcode(request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    import zipfile
    from PIL import Image, ImageDraw, ImageFont

    seats = db.query(Seat).all()
    if not seats:
        raise HTTPException(status_code=400, detail="没有座位可导出")

    # 优先使用环境变量，否则从请求头自动检测（支持反向代理）
    if BASE_URL != "http://localhost:5173":
        base_url = BASE_URL
    else:
        # 支持反向代理的 X-Forwarded-* 头
        scheme = request.headers.get("x-forwarded-proto", request.url.scheme)
        host = request.headers.get("x-forwarded-host", request.headers.get("host", "localhost"))
        base_url = f"{scheme}://{host}"

    def generate_labeled_qr(seat):
        url = f"{base_url}/checkin?token={seat.token}"
        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(url)
        qr.make(fit=True)
        qr_img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
        qr_w, qr_h = qr_img.size
        text_height = 60
        canvas = Image.new("RGB", (qr_w, qr_h + text_height), "white")
        canvas.paste(qr_img, (0, 0))
        draw = ImageDraw.Draw(canvas)
        font = ImageFont.load_default(size=48)
        bbox = draw.textbbox((0, 0), seat.name, font=font)
        text_w = bbox[2] - bbox[0]
        text_x = (qr_w - text_w) // 2
        draw.text((text_x, qr_h + 8), seat.name, fill="black", font=font)
        return canvas

    # A4 at 300 DPI
    page_w, page_h = 2480, 3508
    cols, rows = 3, 3
    per_page = cols * rows
    margin_x, margin_y = 100, 100
    gap_x, gap_y = 50, 70
    cell_w = (page_w - 2 * margin_x - (cols - 1) * gap_x) // cols
    cell_h = (page_h - 2 * margin_y - (rows - 1) * gap_y) // rows

    # Scale QR to fit in cell (leave room for text)
    qr_target_h = cell_h - 80
    qr_target_w = cell_w - 40

    pages = []
    for page_start in range(0, len(seats), per_page):
        page_seats = seats[page_start:page_start + per_page]
        page = Image.new("RGB", (page_w, page_h), "white")
        for idx, seat in enumerate(page_seats):
            row = idx // cols
            col = idx % cols
            labeled_qr = generate_labeled_qr(seat)
            # Resize to fit cell
            scale = min(qr_target_w / labeled_qr.size[0], qr_target_h / labeled_qr.size[1])
            new_size = (int(labeled_qr.size[0] * scale), int(labeled_qr.size[1] * scale))
            labeled_qr = labeled_qr.resize(new_size, Image.LANCZOS)
            # Center in cell
            x = margin_x + col * (cell_w + gap_x) + (cell_w - new_size[0]) // 2
            y = margin_y + row * (cell_h + gap_y) + (cell_h - new_size[1]) // 2
            page.paste(labeled_qr, (x, y))
        pages.append(page)

    if len(pages) == 1:
        buf = io.BytesIO()
        pages[0].save(buf, format="PNG")
        buf.seek(0)
        return StreamingResponse(buf, media_type="image/png")

    # Multiple pages: return ZIP
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for i, page in enumerate(pages):
            page_buf = io.BytesIO()
            page.save(page_buf, format="PNG")
            page_buf.seek(0)
            zf.writestr(f"qrcode_page{i + 1}.png", page_buf.read())
    buf.seek(0)
    return StreamingResponse(buf, media_type="application/zip", headers={"Content-Disposition": "attachment; filename=qrcodes.zip"})
