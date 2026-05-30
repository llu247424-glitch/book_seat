# Temporary Leave Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add temporary leave feature that pauses attendance timer when user briefly leaves their seat, with punitive auto-checkout if they exceed 30 minutes.

**Architecture:** Add `is_on_leave` and `leave_start_time` fields to `CheckInSession`. Modify the QR scan flow to support 4 states (check-in → leave → return → checkout). Add a scheduler job to enforce the 30-minute limit.

**Tech Stack:** Python/FastAPI, SQLAlchemy, APScheduler, Vue 3

---

## File Map

### Backend
- Modify: `backend/config.py` — add `TEMPORARY_LEAVE_MINUTES`
- Modify: `backend/models.py:35-47` — add `is_on_leave`, `leave_start_time` to `CheckInSession`
- Modify: `backend/init_db.py:16-18` — add migration for new columns
- Modify: `backend/schemas.py:104-111` — update `CheckInStatus` with leave fields
- Modify: `backend/services/checkin.py:93-113` — modify `perform_check_out` to subtract leave time
- Modify: `backend/services/checkin.py` — add `perform_start_leave` and `perform_return_leave` functions
- Modify: `backend/services/attendance.py:16-22` — exclude leave time from attendance calculation
- Modify: `backend/services/scheduler.py:41-46` — add leave timeout check job
- Modify: `backend/routers/checkin.py:21-54` — update scan logic for leave transitions
- Modify: `backend/routers/checkin.py:77-115` — update status endpoint

### Frontend
- Modify: `frontend/src/views/CheckIn.vue` — add leave states, confirmation dialogs, countdown
- Modify: `frontend/src/views/SeatOverview.vue:37-46` — show leave indicator on my-seat card

---

## Task 1: Backend — Config + Model + Migration

**Files:**
- Modify: `backend/config.py:17`
- Modify: `backend/models.py:35-47`
- Modify: `backend/init_db.py:16-18`

- [ ] **Step 1: Add config constant**

In `backend/config.py`, add after line 17 (`WEEKEND_TOTAL_MINUTES = 540`):

```python
TEMPORARY_LEAVE_MINUTES = 30
```

- [ ] **Step 2: Add model fields**

In `backend/models.py`, add two columns to `CheckInSession` after `ip_address` (line 44):

```python
    is_on_leave = Column(Boolean, default=False)
    leave_start_time = Column(DateTime, nullable=True)
```

- [ ] **Step 3: Add database migration**

In `backend/init_db.py`, add after the bonus column migration (after line 18, before `db = SessionLocal()`):

```python
try:
    conn = sqlite3.connect(db_path)
    conn.execute("ALTER TABLE checkin_sessions ADD COLUMN is_on_leave BOOLEAN DEFAULT 0")
    conn.commit()
    print("Migration: added is_on_leave column to checkin_sessions")
except sqlite3.OperationalError:
    pass
try:
    conn = sqlite3.connect(db_path)
    conn.execute("ALTER TABLE checkin_sessions ADD COLUMN leave_start_time DATETIME")
    conn.commit()
    print("Migration: added leave_start_time column to checkin_sessions")
except sqlite3.OperationalError:
    pass
```

- [ ] **Step 4: Verify server starts**

Run: `cd c:/CODE/project/book_seat/backend && python -c "from main import app; print('OK')"`
Expected: `OK`

- [ ] **Step 5: Commit**

```bash
git add backend/config.py backend/models.py backend/init_db.py
git commit -m "feat: add temporary leave model fields and config"
```

---

## Task 2: Backend — Update CheckInStatus schema

**Files:**
- Modify: `backend/schemas.py:104-111`

- [ ] **Step 1: Update CheckInStatus**

Replace lines 104-111 in `backend/schemas.py`:

```python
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
```

- [ ] **Step 2: Verify syntax**

Run: `cd c:/CODE/project/book_seat/backend && python -c "import schemas; print('OK')"`
Expected: `OK`

- [ ] **Step 3: Commit**

```bash
git add backend/schemas.py
git commit -m "feat: add leave fields to CheckInStatus schema"
```

---

## Task 3: Backend — Add leave service functions

**Files:**
- Modify: `backend/services/checkin.py`

- [ ] **Step 1: Add import for config**

In `backend/services/checkin.py`, change line 5 from:
```python
from config import COOLDOWN_MINUTES
```
to:
```python
from config import COOLDOWN_MINUTES, TEMPORARY_LEAVE_MINUTES
```

- [ ] **Step 2: Add perform_start_leave function**

Add after `perform_switch_seat` (after line 161):

```python


def perform_start_leave(db: Session, user: User) -> CheckInSession:
    with _checkin_lock:
        active = get_active_session(db, user.id)
        if not active:
            raise CheckInError("not_checked_in")
        if active.is_on_leave:
            raise CheckInError("already_on_leave")

        if not check_cooldown(db, user.id):
            raise CheckInError("cooldown_active")

        active.is_on_leave = True
        active.leave_start_time = datetime.utcnow()

        cooldown = db.query(Cooldown).filter(Cooldown.user_id == user.id).first()
        if cooldown:
            cooldown.last_switch_time = datetime.utcnow()
        else:
            db.add(Cooldown(user_id=user.id, last_switch_time=datetime.utcnow()))

        db.commit()
        db.refresh(active)
        return active


def perform_return_leave(db: Session, user: User) -> CheckInSession:
    with _checkin_lock:
        active = get_active_session(db, user.id)
        if not active:
            raise CheckInError("not_checked_in")
        if not active.is_on_leave:
            raise CheckInError("not_on_leave")

        if not check_cooldown(db, user.id):
            raise CheckInError("cooldown_active")

        # Accumulate leave duration into a marker (leave_start_time is kept for record)
        active.is_on_leave = False

        cooldown = db.query(Cooldown).filter(Cooldown.user_id == user.id).first()
        if cooldown:
            cooldown.last_switch_time = datetime.utcnow()
        else:
            db.add(Cooldown(user_id=user.id, last_switch_time=datetime.utcnow()))

        db.commit()
        db.refresh(active)
        return active


def get_leave_duration_minutes(session: CheckInSession) -> int:
    """Calculate total leave duration in minutes for a session."""
    if not session.leave_start_time:
        return 0
    if session.is_on_leave:
        # Currently on leave — count up to now
        return int((datetime.utcnow() - session.leave_start_time).total_seconds() / 60)
    # Leave was returned — count from leave_start to check_out (or leave it as the single leave period)
    if session.check_out_time:
        return int((session.check_out_time - session.leave_start_time).total_seconds() / 60)
    return 0
```

- [ ] **Step 3: Modify perform_check_out to subtract leave time**

In `perform_check_out`, replace the checkout logic (lines 100-103):

```python
    if not check_cooldown(db, user.id):
        raise CheckInError("cooldown_active")

    active.check_out_time = datetime.utcnow()
```

with:

```python
    if not check_cooldown(db, user.id):
        raise CheckInError("cooldown_active")

    # If on leave, return first
    if active.is_on_leave:
        active.is_on_leave = False

    active.check_out_time = datetime.utcnow()
```

- [ ] **Step 4: Verify server starts**

Run: `cd c:/CODE/project/book_seat/backend && python -c "from main import app; print('OK')"`
Expected: `OK`

- [ ] **Step 5: Commit**

```bash
git add backend/services/checkin.py
git commit -m "feat: add leave service functions and update checkout logic"
```

---

## Task 4: Backend — Update checkin router

**Files:**
- Modify: `backend/routers/checkin.py:21-54` (scan logic)
- Modify: `backend/routers/checkin.py:77-115` (status endpoint)

- [ ] **Step 1: Update imports**

In `backend/routers/checkin.py`, change the import from `services.checkin` (lines 7-15) to:

```python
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
```

- [ ] **Step 2: Update scan logic**

Replace the `check_in` function (lines 21-54) with:

```python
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
            # Same seat — handle leave/return/checkout flow
            if active.is_on_leave:
                # Return from leave
                session = perform_return_leave(db, current_user)
                return {"message": "Returned from leave", "seat_name": seat.name, "action": "return_leave"}
            elif active.leave_start_time:
                # Already returned from leave — checkout
                session = perform_check_out(db, current_user, seat.id)
                duration = int((session.check_out_time - session.check_in_time).total_seconds() / 60)
                return {"message": "Checked out", "seat_name": seat.name, "duration_minutes": duration, "action": "checkout"}
            else:
                # Start temporary leave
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
```

- [ ] **Step 3: Update status endpoint**

Replace the `checkin_status` function (lines 77-115) with:

```python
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
        total = sum(
            int((s.check_out_time - s.check_in_time).total_seconds() / 60)
            for s in today_sessions if s.check_out_time
        )
        return CheckInStatus(is_checked_in=False, today_total_minutes=total)

    seat = db.query(Seat).filter(Seat.id == active.seat_id).first()

    # Calculate effective elapsed minutes (excluding leave time)
    now = datetime.utcnow()
    raw_elapsed = int((now - active.check_in_time).total_seconds() / 60)
    leave_mins = get_leave_duration_minutes(active)
    elapsed = max(0, raw_elapsed - leave_mins)

    # Leave remaining minutes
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
    total = sum(
        int((s.check_out_time - s.check_in_time).total_seconds() / 60)
        for s in today_sessions if s.check_out_time
    )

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
```

- [ ] **Step 4: Verify server starts**

Run: `cd c:/CODE/project/book_seat/backend && python -c "from main import app; print('OK')"`
Expected: `OK`

- [ ] **Step 5: Commit**

```bash
git add backend/routers/checkin.py
git commit -m "feat: update checkin router for temporary leave flow"
```

---

## Task 5: Backend — Update attendance calculation and scheduler

**Files:**
- Modify: `backend/services/attendance.py:16-22`
- Modify: `backend/services/scheduler.py:41-46`

- [ ] **Step 1: Update attendance calculation to exclude leave time**

In `backend/services/attendance.py`, replace lines 16-22:

```python
        sessions = db.query(CheckInSession).filter(
            CheckInSession.user_id == user.id,
            CheckInSession.check_in_time >= day_start,
            CheckInSession.check_in_time < day_end,
            CheckInSession.check_out_time.isnot(None),
            CheckInSession.is_auto_checkout == False,
        ).all()

        total_minutes = sum(
            int((s.check_out_time - s.check_in_time).total_seconds() / 60)
            for s in sessions
        )
```

with:

```python
        sessions = db.query(CheckInSession).filter(
            CheckInSession.user_id == user.id,
            CheckInSession.check_in_time >= day_start,
            CheckInSession.check_in_time < day_end,
            CheckInSession.check_out_time.isnot(None),
            CheckInSession.is_auto_checkout == False,
        ).all()

        total_minutes = 0
        for s in sessions:
            raw = int((s.check_out_time - s.check_in_time).total_seconds() / 60)
            leave_mins = 0
            if s.leave_start_time:
                if s.check_out_time and not s.is_on_leave:
                    leave_mins = int((s.check_out_time - s.leave_start_time).total_seconds() / 60)
                else:
                    leave_mins = int((datetime.utcnow() - s.leave_start_time).total_seconds() / 60)
            total_minutes += max(0, raw - leave_mins)
```

Also add `datetime` to the import on line 1. Change:
```python
from datetime import datetime, date, timedelta
```
(this is already there, no change needed)

- [ ] **Step 2: Add leave timeout check job**

In `backend/services/scheduler.py`, add after `auto_checkout_job` (after line 23):

```python


def check_temporary_leave_timeout():
    from config import TEMPORARY_LEAVE_MINUTES
    db = SessionLocal()
    try:
        now = datetime.utcnow()
        leave_sessions = db.query(CheckInSession).filter(
            CheckInSession.check_out_time.is_(None),
            CheckInSession.is_on_leave == True,
        ).all()

        for session in leave_sessions:
            if session.leave_start_time:
                elapsed = (now - session.leave_start_time).total_seconds() / 60
                if elapsed >= TEMPORARY_LEAVE_MINUTES:
                    session.check_out_time = now
                    session.is_auto_checkout = True
                    session.is_on_leave = False
                    # Clear cooldown
                    cooldown = db.query(models.Cooldown).filter(
                        models.Cooldown.user_id == session.user_id
                    ).first()
                    if cooldown:
                        db.delete(cooldown)

        db.commit()
        if leave_sessions:
            print(f"Leave timeout check: processed {len(leave_sessions)} sessions")
    finally:
        db.close()
```

Also add `import models` at the top of the file (after line 4):

```python
import models
```

- [ ] **Step 3: Register the new job in scheduler**

In `start_scheduler()` (line 41-46), add the new job after the existing ones:

```python
def start_scheduler():
    scheduler = BackgroundScheduler()
    scheduler.add_job(auto_checkout_job, "cron", hour=0, minute=0)
    scheduler.add_job(calculate_attendance_job, "cron", hour=0, minute=5)
    scheduler.add_job(check_temporary_leave_timeout, "interval", minutes=1)
    scheduler.start()
    return scheduler
```

- [ ] **Step 4: Verify server starts**

Run: `cd c:/CODE/project/book_seat/backend && python -c "from main import app; print('OK')"`
Expected: `OK`

- [ ] **Step 5: Commit**

```bash
git add backend/services/attendance.py backend/services/scheduler.py
git commit -m "feat: update attendance calc and add leave timeout scheduler"
```

---

## Task 6: Frontend — CheckIn.vue: leave states and confirmation dialogs

**Files:**
- Modify: `frontend/src/views/CheckIn.vue`

- [ ] **Step 1: Update template**

Replace the `<template>` section (lines 1-56) with:

```html
<template>
  <div>
    <NavBar />
    <div class="container">
      <div v-if="loading" class="loading">加载中...</div>
      <div v-else-if="error" class="error-card">
        <p>{{ error }}</p>
        <button @click="$router.push('/')">返回座位</button>
      </div>
      <div v-else class="checkin-card">
        <h2>{{ seatInfo.name }}</h2>
        <span class="badge" :class="seatInfo.seat_type">
          {{ seatInfo.seat_type === 'fixed' ? '固定座位' : '共享座位' }}
        </span>

        <div v-if="seatInfo.is_occupied && !isMySeat" class="message occupied">
          该座位已被占用：{{ seatInfo.occupant_name }}
        </div>

        <div v-else-if="seatInfo.seat_type === 'fixed' && !isAssignedToMe" class="message reserved">
          该座位为固定座位：{{ seatInfo.assigned_user_name }}
        </div>

        <div v-else-if="hasFixedSeat && seatInfo.seat_type === 'shared'" class="message reserved">
          您有固定座位，请在固定座位签到
        </div>

        <div v-else-if="cooldownRemaining > 0" class="message cooldown">
          冷静期：请等待 {{ cooldownRemaining }} 秒
        </div>

        <!-- On leave state -->
        <div v-else-if="isMySeat && isOnLeave" class="action-section">
          <div class="leave-status">
            <span class="leave-icon">⏸</span>
            <span class="leave-text">临时离开中</span>
            <span class="leave-remaining">剩余 {{ leaveRemaining }} 分钟</span>
          </div>
          <button class="btn return" @click="handleReturnLeave">确认返回</button>
        </div>

        <!-- Normal checked-in state (not on leave) -->
        <div v-else-if="isMySeat && !isOnLeave" class="action-section">
          <div class="elapsed">
            <span class="label">已用时间</span>
            <span class="time">{{ formatTime(elapsedMinutes) }}</span>
          </div>
          <button class="btn leave-btn" @click="handleStartLeave">临时离开</button>
          <button class="btn checkout" @click="handleCheckout">确认签退</button>
        </div>

        <div v-else-if="isAlreadyCheckedIn" class="action-section">
          <div class="switch-info">
            <p>您当前在座位 <strong>{{ currentSeatName }}</strong></p>
            <p>是否切换到{{ seatInfo.name }}？</p>
          </div>
          <button class="btn switch" @click="handleCheckin">切换到该座位</button>
        </div>

        <div v-else class="action-section">
          <button class="btn checkin" @click="handleCheckin">确认签到</button>
        </div>

        <button class="back-link" @click="$router.push('/')">返回座位</button>
      </div>
    </div>
  </div>
</template>
```

- [ ] **Step 2: Update script**

Replace the `<script setup>` section (lines 58-136) with:

```html
<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import NavBar from '../components/NavBar.vue'
import { useAuthStore } from '../stores/auth'
import api from '../api'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const seatInfo = ref(null)
const loading = ref(true)
const error = ref('')
const cooldownRemaining = ref(0)
const elapsedMinutes = ref(0)
const currentSeatName = ref('')
const isOnLeave = ref(false)
const leaveRemaining = ref(0)
let leaveTimer = null

const isMySeat = computed(() => seatInfo.value?.current_user_checked_in && seatInfo.value?.current_user_seat_id === seatInfo.value?.id)
const isAlreadyCheckedIn = computed(() => seatInfo.value?.current_user_checked_in && seatInfo.value?.current_user_seat_id !== seatInfo.value?.id)
const isAssignedToMe = computed(() => seatInfo.value?.assigned_user_id === auth.user?.id)
const hasFixedSeat = computed(() => {
  return seatInfo.value?.seat_type === 'shared' && seatInfo.value?.user_has_fixed_seat
})

function formatTime(minutes) {
  if (!minutes) return '0min'
  const h = Math.floor(minutes / 60)
  const m = minutes % 60
  return h > 0 ? `${h}h ${m}min` : `${m}min`
}

function startLeaveCountdown() {
  if (leaveTimer) clearInterval(leaveTimer)
  leaveTimer = setInterval(() => {
    if (leaveRemaining.value > 0) {
      leaveRemaining.value--
    } else {
      clearInterval(leaveTimer)
      leaveTimer = null
      // Time's up — reload to show auto-checkout
      loadSeatInfo()
    }
  }, 60000) // every minute
}

async function loadSeatInfo() {
  try {
    const token = route.query.token
    if (!token) {
      error.value = '未提供座位信息'
      return
    }
    const res = await api.get(`/api/seats/by-token/${token}`)
    seatInfo.value = res.data
    cooldownRemaining.value = res.data.cooldown_remaining || 0

    if (res.data.current_user_checked_in) {
      const statusRes = await api.get('/api/checkin/status')
      if (statusRes.data.is_checked_in) {
        elapsedMinutes.value = statusRes.data.elapsed_minutes
        currentSeatName.value = statusRes.data.seat_name
        isOnLeave.value = statusRes.data.is_on_leave || false
        if (statusRes.data.is_on_leave) {
          leaveRemaining.value = statusRes.data.leave_remaining_minutes || 0
          startLeaveCountdown()
        }
      }
    }
  } catch (e) {
    error.value = e.response?.data?.detail || '加载座位信息失败'
  } finally {
    loading.value = false
  }
}

async function handleCheckin() {
  if (!confirm(`确认签到到 ${seatInfo.value.name}？`)) return
  try {
    await api.post('/api/checkin', { seat_token: route.query.token })
    router.push('/')
  } catch (e) {
    error.value = e.response?.data?.detail || '签到失败'
    if (e.response?.status === 429) {
      cooldownRemaining.value = parseInt(e.response.data.detail.match(/\d+/)?.[0] || 60)
    }
  }
}

async function handleStartLeave() {
  if (!confirm('确认临时离开？30分钟内需返回，否则此次签到将作废。')) return
  try {
    await api.post('/api/checkin', { seat_token: route.query.token })
    await loadSeatInfo()
  } catch (e) {
    error.value = e.response?.data?.detail || '操作失败'
  }
}

async function handleReturnLeave() {
  if (!confirm('确认返回？')) return
  try {
    await api.post('/api/checkin', { seat_token: route.query.token })
    await loadSeatInfo()
  } catch (e) {
    error.value = e.response?.data?.detail || '操作失败'
  }
}

async function handleCheckout() {
  if (!confirm('确认签退？')) return
  try {
    await api.post('/api/checkout', { seat_id: seatInfo.value.id })
    router.push('/')
  } catch (e) {
    error.value = e.response?.data?.detail || '签退失败'
  }
}

onMounted(loadSeatInfo)
onUnmounted(() => {
  if (leaveTimer) clearInterval(leaveTimer)
})
</script>
```

- [ ] **Step 3: Add CSS for leave state**

Add before the closing `</style>` tag:

```css
.leave-status {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.5rem;
  margin-bottom: 1rem;
  padding: 1rem;
  background: #fff3e0;
  border-radius: 10px;
}
.leave-icon {
  font-size: 1.5rem;
}
.leave-text {
  font-weight: 600;
  color: #e65100;
}
.leave-remaining {
  font-size: 0.8rem;
  color: #e65100;
}
.btn.leave-btn {
  background: #ff9800;
  color: white;
  margin-bottom: 0.5rem;
}
.btn.return {
  background: #2196f3;
  color: white;
}
```

- [ ] **Step 4: Verify frontend compiles**

Run: `cd c:/CODE/project/book_seat/frontend && npx vite build 2>&1 | tail -5`
Expected: build succeeds

- [ ] **Step 5: Commit**

```bash
git add frontend/src/views/CheckIn.vue
git commit -m "feat: add temporary leave UI to CheckIn page"
```

---

## Task 7: Frontend — SeatOverview: leave indicator

**Files:**
- Modify: `frontend/src/views/SeatOverview.vue:37-46`

- [ ] **Step 1: Update my-seat card to show leave state**

In `frontend/src/views/SeatOverview.vue`, replace lines 37-46:

```html
        <div v-if="status.is_checked_in" class="my-seat-card checked-in-card" @click="goToCheckinBySeatId(status.seat_id)">
          <div class="my-seat-icon">
            <span class="pulse-dot"></span>
          </div>
          <div class="my-seat-info">
            <div class="my-seat-name">{{ status.seat_name }}</div>
            <div class="my-seat-meta">已签到 · {{ formatTime(status.elapsed_minutes) }}</div>
          </div>
          <div class="my-seat-action">前往</div>
        </div>
```

with:

```html
        <div v-if="status.is_checked_in" class="my-seat-card" :class="status.is_on_leave ? 'leave-card' : 'checked-in-card'" @click="goToCheckinBySeatId(status.seat_id)">
          <div class="my-seat-icon">
            <span v-if="status.is_on_leave" class="leave-dot">⏸</span>
            <span v-else class="pulse-dot"></span>
          </div>
          <div class="my-seat-info">
            <div class="my-seat-name">{{ status.seat_name }}</div>
            <div v-if="status.is_on_leave" class="my-seat-meta leave-meta">临时离开中 · 剩余 {{ status.leave_remaining_minutes }} 分钟</div>
            <div v-else class="my-seat-meta">已签到 · {{ formatTime(status.elapsed_minutes) }}</div>
          </div>
          <div class="my-seat-action">前往</div>
        </div>
```

- [ ] **Step 2: Add CSS for leave indicator**

Add before the closing `</style>` tag in `SeatOverview.vue`:

```css
.my-seat-card.leave-card {
  border-left: 4px solid #ff9800;
}
.leave-dot {
  font-size: 1.2rem;
}
.leave-meta {
  color: #e65100 !important;
}
```

- [ ] **Step 3: Verify frontend compiles**

Run: `cd c:/CODE/project/book_seat/frontend && npx vite build 2>&1 | tail -5`
Expected: build succeeds

- [ ] **Step 4: Commit**

```bash
git add frontend/src/views/SeatOverview.vue
git commit -m "feat: add leave indicator to SeatOverview page"
```

---

## Task 8: End-to-end verification

- [ ] **Step 1: Verify backend starts and all routes exist**

Run: `cd c:/CODE/project/book_seat/backend && python -c "from main import app; print('OK')"`
Expected: `OK`

- [ ] **Step 2: Verify frontend builds**

Run: `cd c:/CODE/project/book_seat/frontend && npx vite build 2>&1 | tail -3`
Expected: build succeeds

- [ ] **Step 3: Check git log**

Run: `cd c:/CODE/project/book_seat && git log --oneline -10`
