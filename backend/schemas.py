from datetime import datetime, date
from typing import Optional
from pydantic import BaseModel, Field


class Token(BaseModel):
    access_token: str
    token_type: str


class LoginRequest(BaseModel):
    username: str
    password: str
    remember_me: bool = False


class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str = Field(min_length=6)


class UserCreate(BaseModel):
    username: str
    name: str
    password: str = Field(min_length=6)


class UserUpdate(BaseModel):
    name: Optional[str] = None
    role: Optional[str] = None


class StudentUpdate(BaseModel):
    name: str = Field(min_length=1)


class UserOut(BaseModel):
    id: int
    username: str
    name: str
    role: str
    created_at: datetime

    class Config:
        from_attributes = True


class AttendanceGroupCreate(BaseModel):
    name: str = Field(min_length=1)
    teacher_id: int


class AttendanceGroupUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1)
    teacher_id: Optional[int] = None


class AttendanceGroupOut(BaseModel):
    id: int
    name: str
    teacher_id: int
    teacher_name: str
    member_count: int


class GroupMemberAdd(BaseModel):
    student_id: int


class BatchGroupMemberAdd(BaseModel):
    student_ids: list[int] = Field(min_length=1)


class SeatCreate(BaseModel):
    name: str
    seat_type: str  # "fixed" or "shared"
    assigned_user_id: Optional[int] = None


class SeatUpdate(BaseModel):
    name: Optional[str] = None
    seat_type: Optional[str] = None
    assigned_user_id: Optional[int] = None


class SeatOut(BaseModel):
    id: int
    name: str
    seat_type: str
    token: str
    assigned_user_id: Optional[int]
    assigned_user_name: Optional[str] = None
    is_occupied: bool = False
    occupant_name: Optional[str] = None
    occupant_user_id: Optional[int] = None

    class Config:
        from_attributes = True


class SeatPublic(BaseModel):
    id: int
    name: str
    seat_type: str
    assigned_user_id: Optional[int]
    assigned_user_name: Optional[str] = None
    is_occupied: bool = False
    occupant_name: Optional[str] = None
    occupant_user_id: Optional[int] = None

    class Config:
        from_attributes = True


class SeatDetailByToken(BaseModel):
    id: int
    name: str
    seat_type: str
    assigned_user_id: Optional[int]
    assigned_user_name: Optional[str] = None
    is_occupied: bool = False
    occupant_name: Optional[str] = None
    current_user_checked_in: bool = False
    current_user_seat_id: Optional[int] = None


class CheckInRequest(BaseModel):
    seat_token: str


class CheckOutRequest(BaseModel):
    seat_id: int


class CheckInStatus(BaseModel):
    is_checked_in: bool
    seat_id: Optional[int] = None
    seat_name: Optional[str] = None
    check_in_time: Optional[datetime] = None
    elapsed_minutes: Optional[int] = None
    today_total_minutes: int = 0
    is_on_leave: bool = False
    leave_start_time: Optional[datetime] = None
    leave_remaining_minutes: Optional[int] = None


class CheckInSessionOut(BaseModel):
    id: int
    seat_name: str
    check_in_time: datetime
    check_out_time: Optional[datetime]
    is_auto_checkout: bool
    duration_minutes: Optional[int]

    class Config:
        from_attributes = True


class AttendanceRecordOut(BaseModel):
    id: int
    date: date
    total_minutes: int
    is_valid: bool
    is_weekend: bool
    bonus: int = 0

    class Config:
        from_attributes = True


class LeaderboardEntry(BaseModel):
    rank: int
    user_id: int
    name: str
    attendance_rate: float
    valid_count: int
    total_minutes: int


class AdminAttendanceOut(BaseModel):
    user_id: int
    username: str
    name: str
    records: list[AttendanceRecordOut]
    total_valid: int
    total_minutes: int


class ImportResult(BaseModel):
    total: int
    success: int
    skipped: int
    skipped_users: list[str]
    errors: list[str]


class SeatHistoryItem(BaseModel):
    user_name: str
    check_in_time: datetime
    check_out_time: Optional[datetime]
    is_auto_checkout: bool
    duration_minutes: Optional[int]


class SeatHistoryResponse(BaseModel):
    seat_name: str
    sessions: list[SeatHistoryItem]


class UserHistorySession(BaseModel):
    seat_name: str
    check_in_time: datetime
    check_out_time: Optional[datetime]
    is_auto_checkout: bool
    duration_minutes: Optional[int]


class UserHistorySummary(BaseModel):
    total_valid_days: int
    total_minutes: int


class UserHistoryResponse(BaseModel):
    user_name: str
    summary: UserHistorySummary
    sessions: list[UserHistorySession]
