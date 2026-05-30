# Temporary Leave Feature Design

## Overview

Add a "temporary leave" (临时离开) feature that allows users to pause their attendance timer when they briefly leave their seat, with automatic punitive checkout if they exceed the time limit.

## Database Changes

### `checkin_sessions` table — add two columns:
- `is_on_leave`: BOOLEAN, default False — whether the user is currently on temporary leave
- `leave_start_time`: DATETIME, nullable — when the temporary leave started

Migration: add columns via `init_db.py` (existing migration pattern).

## Configuration

In `backend/config.py`:
```python
TEMPORARY_LEAVE_MINUTES = 30
```

## QR Code Scan Flow

Current behavior (no change to these):
- Scan when not checked in → check in
- Scan when checked in to different seat → switch seat

New behavior (same seat scans):
1. **Not checked in** → scan → confirm dialog → check in
2. **Checked in, same seat, not on leave** → scan → confirm dialog → start temporary leave
3. **On temporary leave, same seat** → scan → confirm dialog → return from leave
4. **Returned (normal state), same seat** → scan → confirm dialog → check out

All transitions require user confirmation via dialog.

## Backend Changes

### `checkin.py` (service) — modify scan logic

When scanning the same seat:
- If `is_on_leave=False` and `leave_start_time=None`: start leave (set `is_on_leave=True`, `leave_start_time=now`)
- If `is_on_leave=True`: return from leave (set `is_auto_checkout=False`, accumulate leave duration, clear leave fields)
- If not on leave and has been returned: proceed to checkout

### `checkin.py` (service) — checkout calculation

When checking out normally:
- Subtract leave duration from total minutes
- Leave duration = sum of all leave periods in the session

### `scheduler.py` — add temporary leave timeout check

New job `check_temporary_leave_timeout`:
- Runs every minute
- Queries all sessions where `is_on_leave=True`
- For each, if `now - leave_start_time > TEMPORARY_LEAVE_MINUTES`:
  - Set `is_auto_checkout=True` (punitive — session excluded from attendance)
  - Set `check_out_time=now`
  - Clear leave fields
  - Clear cooldown

### `checkin/status` — include leave state

Add to `CheckInStatus` response:
- `is_on_leave`: bool
- `leave_start_time`: datetime | None
- `leave_remaining_minutes`: int | None (computed)

## Frontend Changes

### `CheckIn.vue`

- Show "临时离开中" status when `is_on_leave=True`
- Display remaining time countdown
- Modify scan result handler to show appropriate confirmation dialogs for each state transition

### `SeatOverview.vue`

- Show "临时离开中" indicator on seats where occupant is on leave

## Files to Modify

### Backend
- `backend/config.py` — add `TEMPORARY_LEAVE_MINUTES`
- `backend/models.py` — add `is_on_leave`, `leave_start_time` to `CheckInSession`
- `backend/init_db.py` — add migration for new columns
- `backend/schemas.py` — update `CheckInStatus` with leave fields
- `backend/routers/checkin.py` — update status endpoint
- `backend/services/checkin.py` — modify scan logic for leave transitions
- `backend/services/scheduler.py` — add timeout check job

### Frontend
- `frontend/src/views/CheckIn.vue` — leave status display and countdown
- `frontend/src/views/SeatOverview.vue` — leave indicator on seats
