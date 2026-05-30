# Admin Attendance Features Design

## Overview

Three new features for the Lab Attendance System:
1. One-click clear all attendance records (semester reset)
2. Admin query: seat occupation history and user attendance history
3. MyAttendance calendar day-click detail modal

## Feature 1: One-click Clear Attendance Records

### Backend

**Endpoint:** `DELETE /api/admin/attendance/clear`

- Auth: admin required
- Deletes all rows from: `attendance_records`, `checkin_sessions`, `cooldowns`
- Returns: `{ "message": "已清空 N 条出勤记录、M 条签到记录" }`

### Frontend

- Location: Admin page, Attendance Statistics Tab, next to the date filter row
- Button: red "清空出勤记录" button
- Confirmation: `confirm()` dialog with warning text
- On success: reload attendance data

## Feature 2: Seat/User Attendance History Query

### Backend

**Endpoint 1:** `GET /api/admin/attendance/seat-history?seat_id=<int>&limit=<int=50>`

- Auth: admin required
- Queries `checkin_sessions` joined with `users` and `seats`
- Returns list of:
  - `user_name`: str
  - `check_in_time`: datetime
  - `check_out_time`: datetime | null
  - `is_auto_checkout`: bool
  - `duration_minutes`: int | null (computed from check_in/out)
- Ordered by `check_in_time` DESC
- Default limit 50

**Endpoint 2:** `GET /api/admin/attendance/user-history?user_id=<int>`

- Auth: admin required
- Queries `checkin_sessions` for the user joined with `seats`
- Returns:
  - `summary`: `{ total_valid_days, total_minutes }` (from attendance_records)
  - `sessions`: list of:
    - `seat_name`: str
    - `check_in_time`: datetime
    - `check_out_time`: datetime | null
    - `is_auto_checkout`: bool
    - `duration_minutes`: int | null
- Ordered by `check_in_time` DESC

### Frontend

- Location: Admin page, Attendance Statistics Tab
- Sub-tabs below the date filter: "出勤汇总" (existing) / "按座位查询" / "按人员查询"
- "按座位查询": dropdown select seat -> table with columns: 用户, 签到时间, 签退时间, 时长
- "按人员查询": dropdown select user -> summary stats + table with columns: 座位, 签到时间, 签退时间, 时长

## Feature 3: MyAttendance Calendar Day Detail

### Backend

**Endpoint:** `GET /api/attendance/my/detail?date=<YYYY-MM-DD>`

- Auth: user required (get_current_user)
- Queries `checkin_sessions` for current user on the given date, joined with `seats`
- Returns list of `CheckInSessionOut`:
  - `id`: int
  - `seat_name`: str
  - `check_in_time`: datetime
  - `check_out_time`: datetime | null
  - `is_auto_checkout`: bool
  - `duration_minutes`: int | null

### Frontend

- Calendar days get `cursor: pointer` style
- Click a day -> fetch `/api/attendance/my/detail?date=YYYY-MM-DD` -> show Modal
- Modal content:
  - Title: "YYYY-MM-DD 出勤详情"
  - Table rows: 签到时间, 座位, 签退时间
  - If `check_out_time` is null, display "下一秒" as checkout text
  - If no sessions, show "当天无签到记录"

## Files to Modify

### Backend
- `backend/routers/admin.py` — add 3 endpoints (clear, seat-history, user-history)
- `backend/routers/attendance.py` — add 1 endpoint (my/detail)
- `backend/schemas.py` — add response schemas if needed

### Frontend
- `frontend/src/views/Admin.vue` — add clear button, sub-tabs, query UI
- `frontend/src/views/MyAttendance.vue` — add click handler, detail modal

## Data Impact

- Feature 1 is destructive: deletes all attendance + checkin + cooldown data
- Features 2 and 3 are read-only queries
- No schema changes needed (all tables already exist)
