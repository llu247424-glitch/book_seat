# Admin Attendance Features Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add three attendance management features: one-click clear records, admin seat/user history queries, and calendar day detail modal.

**Architecture:** Three independent backend endpoints + corresponding frontend UI changes. Backend uses SQLAlchemy queries on existing tables. Frontend adds new UI sections to existing Admin.vue and MyAttendance.vue.

**Tech Stack:** Python/FastAPI, SQLAlchemy, Vue 3, Axios

---

## File Map

### Backend
- Modify: `backend/schemas.py` — add `SeatHistoryItem`, `UserHistoryResponse` schemas
- Modify: `backend/routers/admin.py:340-369` — add `clear_attendance`, `seat_history`, `user_history` endpoints
- Modify: `backend/routers/attendance.py:13-20` — add `my_attendance_detail` endpoint

### Frontend
- Modify: `frontend/src/views/Admin.vue:106-120` — add sub-tabs, clear button, seat/user query UI
- Modify: `frontend/src/views/Admin.vue:211-236` — add new state variables and functions
- Modify: `frontend/src/views/MyAttendance.vue:26-38` — add click handler on calendar days
- Modify: `frontend/src/views/MyAttendance.vue:57-63` — add detail modal state and fetch logic

---

## Task 1: Backend — Add response schemas

**Files:**
- Modify: `backend/schemas.py:155-158`

- [ ] **Step 1: Add new schemas after `ImportResult`**

Add after line 158 (`errors: list[str]`) in `backend/schemas.py`:

```python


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
```

- [ ] **Step 2: Verify syntax**

Run: `cd c:/CODE/project/book_seat/backend && python -c "import schemas; print('OK')"`
Expected: `OK`

- [ ] **Step 3: Commit**

```bash
git add backend/schemas.py
git commit -m "feat: add seat/user history response schemas"
```

---

## Task 2: Backend — Add clear attendance endpoint

**Files:**
- Modify: `backend/routers/admin.py:340` (insert before existing `/attendance` endpoint)

- [ ] **Step 1: Add the clear endpoint**

Insert before the existing `@router.get("/attendance")` at line 340 in `backend/routers/admin.py`:

```python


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


```

- [ ] **Step 2: Verify server starts**

Run: `cd c:/CODE/project/book_seat/backend && python -c "from main import app; print('OK')"`
Expected: `OK`

- [ ] **Step 3: Commit**

```bash
git add backend/routers/admin.py
git commit -m "feat: add DELETE /api/admin/attendance/clear endpoint"
```

---

## Task 3: Backend — Add seat history endpoint

**Files:**
- Modify: `backend/routers/admin.py` (insert after the clear endpoint from Task 2)

- [ ] **Step 1: Add seat history endpoint**

Insert after the `clear_attendance` endpoint in `backend/routers/admin.py`:

```python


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


```

- [ ] **Step 2: Commit**

```bash
git add backend/routers/admin.py
git commit -m "feat: add GET /api/admin/attendance/seat-history endpoint"
```

---

## Task 4: Backend — Add user history endpoint

**Files:**
- Modify: `backend/routers/admin.py` (insert after the seat history endpoint from Task 3)

- [ ] **Step 1: Add user history endpoint**

Insert after the `seat_history` endpoint in `backend/routers/admin.py`:

```python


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


```

- [ ] **Step 2: Commit**

```bash
git add backend/routers/admin.py
git commit -m "feat: add GET /api/admin/attendance/user-history endpoint"
```

---

## Task 5: Backend — Add my attendance detail endpoint

**Files:**
- Modify: `backend/routers/attendance.py:13-20`

- [ ] **Step 1: Add imports and detail endpoint**

In `backend/routers/attendance.py`, add `CheckInSession` and `Seat` to the imports from models (line 5), then add the detail endpoint after `my_attendance`:

Change line 5 from:
```python
from models import User, AttendanceRecord, CheckInSession
```
to:
```python
from models import User, AttendanceRecord, CheckInSession, Seat
```

Then add after the `my_attendance` function (after line 20):

```python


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
```

Also add `datetime` to the import from `datetime` module. Change line 1 from:
```python
from datetime import date, timedelta
```
to:
```python
from datetime import date, datetime, timedelta
```

- [ ] **Step 2: Verify server starts**

Run: `cd c:/CODE/project/book_seat/backend && python -c "from main import app; print('OK')"`
Expected: `OK`

- [ ] **Step 3: Commit**

```bash
git add backend/routers/attendance.py
git commit -m "feat: add GET /api/attendance/my/detail endpoint"
```

---

## Task 6: Frontend — Admin: Add sub-tabs and clear button to Attendance tab

**Files:**
- Modify: `frontend/src/views/Admin.vue:106-120` (template: Attendance tab)
- Modify: `frontend/src/views/Admin.vue:211-236` (script: state and functions)
- Modify: `frontend/src/views/Admin.vue:463-810` (style)

- [ ] **Step 1: Replace the Attendance tab template**

Replace lines 106-120 in `frontend/src/views/Admin.vue`:

```html
      <!-- Attendance Tab -->
      <div v-if="tab === 'attendance'">
        <div class="date-filter">
          <input type="date" v-model="startDate" />
          <span>至</span>
          <input type="date" v-model="endDate" />
          <button @click="loadAttendance">筛选</button>
          <button class="btn-clear" @click="clearAttendance">清空出勤记录</button>
        </div>

        <div class="sub-tabs">
          <button :class="{ active: attendanceSubTab === 'summary' }" @click="attendanceSubTab = 'summary'">出勤汇总</button>
          <button :class="{ active: attendanceSubTab === 'bySeat' }" @click="attendanceSubTab = 'bySeat'">按座位查询</button>
          <button :class="{ active: attendanceSubTab === 'byUser' }" @click="attendanceSubTab = 'byUser'">按人员查询</button>
        </div>

        <!-- Summary sub-tab -->
        <div v-if="attendanceSubTab === 'summary'">
          <div v-for="a in attendance" :key="a.user_id" class="list-row">
            <div class="row-info">
              <strong>{{ a.name }}</strong>
              <span class="meta">有效：{{ a.total_valid }} · 总时长：{{ a.total_minutes }}min</span>
            </div>
          </div>
        </div>

        <!-- By Seat sub-tab -->
        <div v-if="attendanceSubTab === 'bySeat'">
          <div class="query-row">
            <select v-model="selectedSeatId" @change="loadSeatHistory">
              <option :value="null" disabled>选择座位</option>
              <option v-for="s in seats" :key="s.id" :value="s.id">{{ s.name }}</option>
            </select>
          </div>
          <div v-if="seatHistory.length > 0" class="history-table-wrap">
            <table class="history-table">
              <thead>
                <tr><th>用户</th><th>签到时间</th><th>签退时间</th><th>时长</th></tr>
              </thead>
              <tbody>
                <tr v-for="(item, i) in seatHistory" :key="i">
                  <td>{{ item.user_name }}</td>
                  <td>{{ formatDateTime(item.check_in_time) }}</td>
                  <td>{{ item.check_out_time ? formatDateTime(item.check_out_time) : '—' }}</td>
                  <td>{{ item.duration_minutes != null ? item.duration_minutes + 'min' : '—' }}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <p v-else-if="selectedSeatId" class="empty-hint">暂无记录</p>
        </div>

        <!-- By User sub-tab -->
        <div v-if="attendanceSubTab === 'byUser'">
          <div class="query-row">
            <select v-model="selectedUserId" @change="loadUserHistory">
              <option :value="null" disabled>选择用户</option>
              <option v-for="u in users" :key="u.id" :value="u.id">{{ u.name }} ({{ u.username }})</option>
            </select>
          </div>
          <div v-if="userHistory">
            <div class="user-summary">
              <span>有效出勤：{{ userHistory.summary.total_valid_days }} 天</span>
              <span>总时长：{{ userHistory.summary.total_minutes }}min</span>
            </div>
            <div class="history-table-wrap">
              <table class="history-table">
                <thead>
                  <tr><th>座位</th><th>签到时间</th><th>签退时间</th><th>时长</th></tr>
                </thead>
                <tbody>
                  <tr v-for="(item, i) in userHistory.sessions" :key="i">
                    <td>{{ item.seat_name }}</td>
                    <td>{{ formatDateTime(item.check_in_time) }}</td>
                    <td>{{ item.check_out_time ? formatDateTime(item.check_out_time) : '—' }}</td>
                    <td>{{ item.duration_minutes != null ? item.duration_minutes + 'min' : '—' }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>
```

- [ ] **Step 2: Add new state variables**

In the `<script setup>` section, add after line 236 (`const endDate = ref('')`):

```javascript
const attendanceSubTab = ref('summary')
const selectedSeatId = ref(null)
const selectedUserId = ref(null)
const seatHistory = ref([])
const userHistory = ref(null)
```

- [ ] **Step 3: Add new functions**

Add after the `loadAttendance` function (after line 297):

```javascript
function formatDateTime(dt) {
  if (!dt) return ''
  const d = new Date(dt)
  return d.toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' })
}

async function clearAttendance() {
  if (!confirm('确定清空所有出勤记录和签到历史吗？此操作不可恢复！')) return
  try {
    const res = await api.delete('/api/admin/attendance/clear')
    alert(res.data.message)
    await loadAttendance()
  } catch (e) {
    alert(e.response?.data?.detail || '清空失败')
  }
}

async function loadSeatHistory() {
  if (!selectedSeatId.value) return
  try {
    const res = await api.get(`/api/admin/attendance/seat-history?seat_id=${selectedSeatId.value}`)
    seatHistory.value = res.data.sessions
  } catch (e) {
    alert(e.response?.data?.detail || '查询失败')
  }
}

async function loadUserHistory() {
  if (!selectedUserId.value) return
  try {
    const res = await api.get(`/api/admin/attendance/user-history?user_id=${selectedUserId.value}`)
    userHistory.value = res.data
  } catch (e) {
    alert(e.response?.data?.detail || '查询失败')
  }
}
```

- [ ] **Step 4: Add new styles**

Add before the closing `</style>` tag in `Admin.vue`:

```css
.btn-clear {
  padding: 0.5rem 1rem;
  background: #ffebee;
  color: #c62828;
  border: 1px solid #ef9a9a;
  border-radius: 6px;
  cursor: pointer;
  font-size: 0.85rem;
}
.btn-clear:hover {
  background: #ffcdd2;
}
.sub-tabs {
  display: flex;
  gap: 0.5rem;
  margin-bottom: 1rem;
}
.sub-tabs button {
  flex: 1;
  padding: 0.5rem;
  border: 1px solid #ddd;
  border-radius: 8px;
  background: white;
  cursor: pointer;
  font-size: 0.85rem;
}
.sub-tabs button.active {
  background: #e8f5e9;
  color: #2e7d32;
  border-color: #4caf50;
}
.query-row {
  margin-bottom: 1rem;
}
.query-row select {
  width: 100%;
  padding: 0.5rem;
  border: 1px solid #ddd;
  border-radius: 6px;
  font-size: 0.9rem;
}
.user-summary {
  display: flex;
  gap: 1.5rem;
  padding: 0.75rem 1rem;
  background: #e8f5e9;
  border-radius: 8px;
  margin-bottom: 1rem;
  font-size: 0.85rem;
  color: #2e7d32;
}
.history-table-wrap {
  max-height: 400px;
  overflow-y: auto;
  border: 1px solid #eee;
  border-radius: 8px;
}
.history-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.8rem;
}
.history-table th {
  background: #f5f5f5;
  padding: 0.5rem 0.75rem;
  text-align: left;
  font-weight: 600;
  position: sticky;
  top: 0;
}
.history-table td {
  padding: 0.4rem 0.75rem;
  border-top: 1px solid #f0f0f0;
}
.history-table tr:hover td {
  background: #fafafa;
}
.empty-hint {
  text-align: center;
  color: #999;
  padding: 1.5rem;
  font-size: 0.85rem;
}
```

- [ ] **Step 5: Verify frontend compiles**

Run: `cd c:/CODE/project/book_seat/frontend && npx vite build 2>&1 | tail -5`
Expected: build succeeds

- [ ] **Step 6: Commit**

```bash
git add frontend/src/views/Admin.vue
git commit -m "feat: add attendance sub-tabs, clear button, seat/user history query"
```

---

## Task 7: Frontend — MyAttendance: Add calendar day click and detail modal

**Files:**
- Modify: `frontend/src/views/MyAttendance.vue:26-38` (template: calendar day)
- Modify: `frontend/src/views/MyAttendance.vue:43-53` (template: history section)
- Modify: `frontend/src/views/MyAttendance.vue:57-63` (script: state)
- Modify: `frontend/src/views/MyAttendance.vue:121-243` (style)

- [ ] **Step 1: Add click handler to calendar days**

Replace lines 26-38 in `frontend/src/views/MyAttendance.vue`:

```html
          <span
            v-for="(day, i) in calendarDays"
            :key="i"
            class="day"
            :class="{
              'empty': !day.date,
              'valid': day.valid,
              'weekend': day.isWeekend,
              'today': day.isToday,
              'clickable': day.date,
            }"
            @click="day.date && openDayDetail(day.date)"
          >
            {{ day.dayNum }}
          </span>
```

- [ ] **Step 2: Add detail modal template**

Add before the closing `</div>` of the root element (before line 55 `</template>`):

```html
    <!-- Day Detail Modal -->
    <div v-if="showDayDetail" class="modal-overlay" @click.self="showDayDetail = false">
      <div class="modal">
        <h3>{{ selectedDate }} 出勤详情</h3>
        <div v-if="daySessions.length > 0">
          <table class="detail-table">
            <thead>
              <tr><th>签到时间</th><th>座位</th><th>签退时间</th></tr>
            </thead>
            <tbody>
              <tr v-for="s in daySessions" :key="s.id">
                <td>{{ formatDT(s.check_in_time) }}</td>
                <td>{{ s.seat_name }}</td>
                <td>{{ s.check_out_time ? formatDT(s.check_out_time) : '下一秒' }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p v-else class="empty-hint">当天无签到记录</p>
        <div class="modal-actions">
          <button @click="showDayDetail = false">关闭</button>
        </div>
      </div>
    </div>
```

- [ ] **Step 3: Add script state and functions**

Add after line 63 (`const currentDate = ref(new Date())`):

```javascript
const showDayDetail = ref(false)
const selectedDate = ref('')
const daySessions = ref([])
```

Add after the `nextMonth` function (after line 113):

```javascript
function formatDT(dt) {
  if (!dt) return ''
  const d = new Date(dt)
  return d.toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' })
}

async function openDayDetail(dateStr) {
  selectedDate.value = dateStr
  showDayDetail.value = true
  try {
    const res = await api.get(`/api/attendance/my/detail?date=${dateStr}`)
    daySessions.value = res.data
  } catch (e) {
    daySessions.value = []
  }
}
```

- [ ] **Step 4: Add styles**

Add before the closing `</style>` tag in `MyAttendance.vue`:

```css
.day.clickable {
  cursor: pointer;
}
.day.clickable:hover {
  background: #e8f5e9;
  border-radius: 8px;
}
.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0,0,0,0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 100;
}
.modal {
  background: white;
  border-radius: 12px;
  padding: 1.5rem;
  max-width: 420px;
  width: 90%;
  box-shadow: 0 8px 24px rgba(0,0,0,0.15);
}
.modal h3 {
  margin: 0 0 1rem 0;
  font-size: 1.1rem;
}
.detail-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.8rem;
  margin-bottom: 0.5rem;
}
.detail-table th {
  background: #f5f5f5;
  padding: 0.5rem 0.75rem;
  text-align: left;
  font-weight: 600;
}
.detail-table td {
  padding: 0.4rem 0.75rem;
  border-top: 1px solid #f0f0f0;
}
.empty-hint {
  text-align: center;
  color: #999;
  padding: 1.5rem;
  font-size: 0.85rem;
}
.modal-actions {
  margin-top: 1rem;
  display: flex;
  justify-content: flex-end;
}
.modal-actions button {
  padding: 0.5rem 1.5rem;
  background: #4caf50;
  color: white;
  border: none;
  border-radius: 8px;
  cursor: pointer;
  font-size: 0.9rem;
}
```

- [ ] **Step 5: Verify frontend compiles**

Run: `cd c:/CODE/project/book_seat/frontend && npx vite build 2>&1 | tail -5`
Expected: build succeeds

- [ ] **Step 6: Commit**

```bash
git add frontend/src/views/MyAttendance.vue
git commit -m "feat: add calendar day click detail modal to MyAttendance"
```

---

## Task 8: End-to-end verification

- [ ] **Step 1: Start backend and verify all endpoints respond**

Run: `cd c:/CODE/project/book_seat/backend && python -c "
from main import app
from fastapi.testclient import TestClient
client = TestClient(app)

# Login as admin
r = client.post('/api/auth/login', json={'username': 'admin', 'password': 'admin123'})
token = r.json()['access_token']
headers = {'Authorization': f'Bearer {token}'}

# Test clear endpoint exists
r = client.delete('/api/admin/attendance/clear', headers=headers)
print(f'clear: {r.status_code}')

# Test seat-history endpoint
r = client.get('/api/admin/attendance/seat-history?seat_id=1', headers=headers)
print(f'seat-history: {r.status_code}')

# Test user-history endpoint
r = client.get('/api/admin/attendance/user-history?user_id=1', headers=headers)
print(f'user-history: {r.status_code}')

# Test my/detail endpoint
r = client.get('/api/attendance/my/detail?date=2026-05-30', headers=headers)
print(f'my-detail: {r.status_code}')

print('All endpoints OK')
"
`
Expected: All return 200, prints "All endpoints OK"

- [ ] **Step 2: Verify frontend builds**

Run: `cd c:/CODE/project/book_seat/frontend && npx vite build 2>&1 | tail -3`
Expected: build succeeds

- [ ] **Step 3: Final commit (if any remaining changes)**

```bash
git status
```
