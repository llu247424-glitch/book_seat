import csv
from datetime import date, datetime

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from auth import hash_password, require_teacher
from database import get_db
from models import AttendanceGroup, AttendanceRecord, CheckInSession, GroupMember, Seat, User
from schemas import BatchGroupMemberAdd, ImportResult, StudentUpdate, UserCreate, UserOut
from services.checkin import get_leave_duration_minutes
from utils import local_today


router = APIRouter(prefix="/api/teacher", tags=["teacher"])


def _get_teacher_group(db: Session, teacher_id: int) -> AttendanceGroup:
    group = db.query(AttendanceGroup).filter(AttendanceGroup.teacher_id == teacher_id).first()
    if not group:
        raise HTTPException(status_code=404, detail="尚未为该老师配置出勤组")
    return group


def _get_owned_student(db: Session, teacher_id: int, student_id: int) -> User:
    group = _get_teacher_group(db, teacher_id)
    student = (
        db.query(User)
        .join(GroupMember, GroupMember.student_id == User.id)
        .filter(
            GroupMember.group_id == group.id,
            User.id == student_id,
            User.role == "user",
        )
        .first()
    )
    if not student:
        raise HTTPException(status_code=404, detail="学生不在当前老师的出勤组中")
    return student


@router.get("/group")
def get_group(teacher: User = Depends(require_teacher), db: Session = Depends(get_db)):
    group = _get_teacher_group(db, teacher.id)
    return {
        "id": group.id,
        "name": group.name,
        "teacher_id": teacher.id,
        "teacher_name": teacher.name,
        "member_count": len(group.members),
    }


@router.get("/students", response_model=list[UserOut])
def list_students(teacher: User = Depends(require_teacher), db: Session = Depends(get_db)):
    group = _get_teacher_group(db, teacher.id)
    return (
        db.query(User)
        .join(GroupMember, GroupMember.student_id == User.id)
        .filter(GroupMember.group_id == group.id, User.role == "user")
        .order_by(User.name, User.username)
        .all()
    )


@router.get("/available-students", response_model=list[UserOut])
def list_available_students(
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    _get_teacher_group(db, teacher.id)
    assigned_student_ids = db.query(GroupMember.student_id)
    return db.query(User).filter(
        User.role == "user",
        ~User.id.in_(assigned_student_ids),
    ).order_by(User.name, User.username).all()


@router.post("/students", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_student(
    request: UserCreate,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    group = _get_teacher_group(db, teacher.id)
    if db.query(User).filter(User.username == request.username).first():
        raise HTTPException(status_code=400, detail="用户名已存在")

    student = User(
        username=request.username,
        name=request.name,
        password_hash=hash_password(request.password),
        role="user",
    )
    db.add(student)
    db.flush()
    db.add(GroupMember(group_id=group.id, student_id=student.id))
    db.commit()
    db.refresh(student)
    return student


@router.post("/students/{student_id}/bind", response_model=UserOut)
def bind_existing_student(
    student_id: int,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    group = _get_teacher_group(db, teacher.id)
    student = db.query(User).filter(User.id == student_id, User.role == "user").first()
    if not student:
        raise HTTPException(status_code=404, detail="学生账号不存在")
    if db.query(GroupMember).filter(GroupMember.student_id == student.id).first():
        raise HTTPException(status_code=400, detail="该学生已经属于其他出勤组")

    db.add(GroupMember(group_id=group.id, student_id=student.id))
    db.commit()
    db.refresh(student)
    return student


@router.post("/student-bindings/batch")
def bind_existing_students_batch(
    request: BatchGroupMemberAdd,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    group = _get_teacher_group(db, teacher.id)
    requested_ids = list(dict.fromkeys(request.student_ids))
    students = db.query(User).filter(
        User.id.in_(requested_ids),
        User.role == "user",
    ).all()
    students_by_id = {student.id: student for student in students}
    assigned_ids = {
        row[0]
        for row in db.query(GroupMember.student_id).filter(
            GroupMember.student_id.in_(requested_ids)
        ).all()
    }

    added = []
    skipped = []
    for student_id in requested_ids:
        student = students_by_id.get(student_id)
        if not student or student_id in assigned_ids:
            skipped.append(student_id)
            continue
        db.add(GroupMember(group_id=group.id, student_id=student_id))
        added.append(student_id)

    db.commit()
    return {
        "requested": len(requested_ids),
        "added": len(added),
        "skipped": len(skipped),
        "added_student_ids": added,
        "skipped_student_ids": skipped,
    }


@router.post("/students/import", response_model=ImportResult)
def import_students(
    file: UploadFile = File(...),
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    group = _get_teacher_group(db, teacher.id)
    content = file.file.read()
    if len(content) > 2 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="文件大小不能超过 2MB")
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
    seen_usernames = set()
    for line_number, row in enumerate(reader, start=2):
        total += 1
        username = row.get("username", "").strip()
        name = row.get("name", "").strip()
        password = row.get("password", "").strip()
        if not username or not name or not password:
            errors.append(f"第 {line_number} 行：字段不能为空")
            continue
        if len(password) < 6:
            errors.append(f"第 {line_number} 行：密码至少需要6位")
            continue
        if username in seen_usernames or db.query(User).filter(User.username == username).first():
            skipped.append(username)
            continue

        seen_usernames.add(username)
        student = User(
            username=username,
            name=name,
            password_hash=hash_password(password),
            role="user",
        )
        db.add(student)
        db.flush()
        db.add(GroupMember(group_id=group.id, student_id=student.id))
        success += 1

    db.commit()
    return ImportResult(
        total=total,
        success=success,
        skipped=len(skipped),
        skipped_users=skipped,
        errors=errors,
    )


@router.put("/students/{student_id}", response_model=UserOut)
def update_student(
    student_id: int,
    request: StudentUpdate,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    student = _get_owned_student(db, teacher.id, student_id)
    student.name = request.name.strip()
    db.commit()
    db.refresh(student)
    return student


@router.delete("/students/{student_id}")
def remove_student(
    student_id: int,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    student = _get_owned_student(db, teacher.id, student_id)
    membership = db.query(GroupMember).filter(GroupMember.student_id == student.id).first()
    db.delete(membership)
    db.commit()
    return {"message": f"已将 {student.name} 移出出勤组，账号和历史出勤已保留"}


@router.post("/students/{student_id}/reset-password")
def reset_student_password(
    student_id: int,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    student = _get_owned_student(db, teacher.id, student_id)
    student.password_hash = hash_password("123456")
    db.commit()
    return {"message": "密码已重置为 123456"}


@router.get("/attendance")
def group_attendance(
    start_date: date = Query(default=None),
    end_date: date = Query(default=None),
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    group = _get_teacher_group(db, teacher.id)
    start_date = start_date or local_today().replace(day=1)
    end_date = end_date or local_today()
    if start_date > end_date:
        raise HTTPException(status_code=400, detail="开始日期不能晚于结束日期")

    students = (
        db.query(User)
        .join(GroupMember, GroupMember.student_id == User.id)
        .filter(GroupMember.group_id == group.id, User.role == "user")
        .order_by(User.name, User.username)
        .all()
    )
    result = []
    for student in students:
        records = db.query(AttendanceRecord).filter(
            AttendanceRecord.user_id == student.id,
            AttendanceRecord.date >= start_date,
            AttendanceRecord.date <= end_date,
        ).order_by(AttendanceRecord.date).all()
        result.append({
            "user_id": student.id,
            "username": student.username,
            "name": student.name,
            "records": records,
            "total_valid": sum(1 for record in records if record.is_valid)
            + sum(record.bonus or 0 for record in records),
            "total_minutes": sum(record.total_minutes for record in records),
        })
    return result


@router.get("/seat-status")
def group_seat_status(
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    group = _get_teacher_group(db, teacher.id)
    students = (
        db.query(User)
        .join(GroupMember, GroupMember.student_id == User.id)
        .filter(GroupMember.group_id == group.id, User.role == "user")
        .order_by(User.name, User.username)
        .all()
    )
    student_ids = [student.id for student in students]
    sessions = []
    if student_ids:
        sessions = db.query(CheckInSession).filter(
            CheckInSession.user_id.in_(student_ids),
            CheckInSession.check_out_time.is_(None),
        ).all()
    sessions_by_user = {session.user_id: session for session in sessions}
    seat_ids = {session.seat_id for session in sessions}
    seats_by_id = {}
    if seat_ids:
        seats_by_id = {
            seat.id: seat
            for seat in db.query(Seat).filter(Seat.id.in_(seat_ids)).all()
        }

    now = datetime.utcnow()
    result = []
    for student in students:
        session = sessions_by_user.get(student.id)
        if not session:
            result.append({
                "user_id": student.id,
                "username": student.username,
                "name": student.name,
                "is_checked_in": False,
                "seat_id": None,
                "seat_name": None,
                "check_in_time": None,
                "elapsed_minutes": 0,
                "is_on_leave": False,
            })
            continue

        raw_elapsed = int((now - session.check_in_time).total_seconds() / 60)
        elapsed = max(0, raw_elapsed - get_leave_duration_minutes(session))
        seat = seats_by_id.get(session.seat_id)
        result.append({
            "user_id": student.id,
            "username": student.username,
            "name": student.name,
            "is_checked_in": True,
            "seat_id": session.seat_id,
            "seat_name": seat.name if seat else "未知座位",
            "check_in_time": session.check_in_time,
            "elapsed_minutes": elapsed,
            "is_on_leave": session.is_on_leave,
        })
    return result


@router.get("/attendance/{student_id}")
def student_attendance_history(
    student_id: int,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    student = _get_owned_student(db, teacher.id, student_id)
    records = db.query(AttendanceRecord).filter(
        AttendanceRecord.user_id == student.id,
    ).order_by(AttendanceRecord.date.desc()).all()
    sessions = db.query(CheckInSession).filter(
        CheckInSession.user_id == student.id,
    ).order_by(CheckInSession.check_in_time.desc()).all()

    session_list = []
    for session in sessions:
        seat = db.query(Seat).filter(Seat.id == session.seat_id).first()
        duration = None
        if session.check_out_time:
            raw = int((session.check_out_time - session.check_in_time).total_seconds() / 60)
            duration = max(0, raw - (session.total_leave_minutes or 0))
        session_list.append({
            "seat_name": seat.name if seat else "未知",
            "check_in_time": session.check_in_time,
            "check_out_time": session.check_out_time,
            "is_auto_checkout": session.is_auto_checkout,
            "duration_minutes": duration,
        })

    return {
        "user_name": student.name,
        "summary": {
            "total_valid_days": sum(1 for record in records if record.is_valid)
            + sum(record.bonus or 0 for record in records),
            "total_minutes": sum(record.total_minutes for record in records),
        },
        "sessions": session_list,
    }
