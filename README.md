# 实验室座位考勤系统

基于 QR 码扫描的实验室座位签到与出勤管理系统。

## 功能

- **座位签到/签退** — 扫描座位二维码完成签到，支持座位切换、冷静期防抖
- **临时离开** — 支持临时离开（30 分钟限时），超时自动签退，签到记录作废
- **座位管理** — 固定座位（绑定用户）和共享座位两种类型
- **出勤统计** — 每日有效出勤 ≥ 180 分钟，周末特殊规则，月度日历视图
- **排行榜** — 按出勤率排名（本周/本月）
- **管理后台** — 用户/座位/出勤管理，批量导入用户，QR 码批量导出
- **出勤分组** — 老师管理自己的学生并查看组内出勤，总管理员管理全部分组和出勤
- **出勤详情** — 查看每日签到/签退时间记录，支持日历视图

## 技术栈

| 层 | 技术 |
|---|------|
| 后端 | Python, FastAPI, SQLAlchemy, SQLite |
| 前端 | Vue 3, Vite, Pinia, Vue Router |
| 认证 | JWT (24h 过期) |
| 定时任务 | APScheduler (午夜自动签退 + 出勤计算) |

## 快速启动

### 环境要求

- Python 3.10+
- Node.js 18+

### 安装

```bash
# 后端依赖
cd backend
pip install -r requirements.txt

# 前端依赖
cd ../frontend
npm install
```

### 启动

**方式一：一键启动（Windows）**

```bash
start.bat
```

**方式二：分别启动**

```bash
# 终端 1 — 后端
cd backend
python -m uvicorn main:app --reload --port 8000

# 终端 2 — 前端
cd frontend
npm run dev
```

前端：http://localhost:5173
后端 API：http://localhost:8000

### 默认管理员

- 用户名：`admin`
- 密码：`admin123`

## 项目结构

```
backend/
  main.py            # 应用入口
  models.py          # 数据模型 (User, Seat, CheckInSession, AttendanceRecord)
  schemas.py         # Pydantic 模式
  auth.py            # JWT 认证
  config.py          # 配置常量
  routers/           # API 路由 (auth, admin, checkin, seats, attendance)
  services/          # 业务逻辑 (签到, 出勤计算, 定时任务)
frontend/
  src/
    views/           # 页面 (Login, SeatOverview, CheckIn, MyAttendance, Leaderboard, Admin)
    components/      # 组件 (NavBar)
    stores/          # Pinia 状态管理
    api/             # Axios 实例
docs/
  DEVELOPMENT_RULES.md  # 开发规范文档
```

## API 概览

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/auth/login` | 登录 |
| GET | `/api/seats` | 座位列表 |
| POST | `/api/checkin` | 签到 |
| POST | `/api/checkout` | 签退 |
| GET | `/api/checkin/status` | 签到状态 |
| GET | `/api/attendance/my` | 我的出勤 |
| GET | `/api/attendance/leaderboard` | 排行榜 |
| POST | `/api/admin/users/import` | 批量导入用户 |
| GET | `/api/admin/seats/qrcode-batch` | 批量导出 QR 码 |

## 服务器部署

### 一键部署（Linux）

```bash
# 下载部署脚本
wget https://raw.githubusercontent.com/s7win99/book_seat/master/deploy.sh

# 执行部署
sudo bash deploy.sh
```

脚本自动完成：安装依赖 → 克隆代码 → 构建前端 → 配置 systemd 服务 → 配置 Nginx

部署完成后访问 `http://服务器IP`，默认管理员：`admin` / `admin123`

### 环境变量配置

创建 `.env` 文件（参考 `.env.example`）：

```bash
# 数据库配置
DATABASE_URL=sqlite:///./lab_attendance.db

# 安全配置（必须修改！）
SECRET_KEY=your-secret-key-here

# 服务地址配置（用于二维码生成）
BASE_URL=http://your-server-address:port

# 签到规则配置
COOLDOWN_MINUTES=1
VALID_ATTENDANCE_MINUTES=180
TEMPORARY_LEAVE_MINUTES=30
```

> **重要**：`BASE_URL` 必须设置为前端访问地址，否则二维码将无法访问！

### 常用运维命令

```bash
# 查看后端状态
sudo systemctl status lab-attendance

# 查看实时日志
sudo journalctl -u lab-attendance -f

# 重启后端
sudo systemctl restart lab-attendance

# 更新代码
cd /opt/book_seat && sudo git pull && sudo bash deploy.sh
```

## 签到规则

- 每人同时只能签到一个座位
- 固定座位仅限绑定用户使用
- 有固定座位的用户不能使用共享座位
- 切换座位需等待 1 分钟冷静期
- 每日 00:00 自动签退（不计入有效时长）
- 有效出勤：每日 ≥ 180 分钟
- 临时离开限时 30 分钟，超时自动签退并取消本次签到记录

## 近期更新

### 2026-06-01

#### ✨ 新增功能
- **出勤记录导出** — 用户端和管理端均支持导出出勤记录为 CSV 文件
- **排行榜优化** — 默认显示 Top 10，支持展开全部，底部固定显示"我的排名"
- **座位状态自动刷新** — 座位概览页每 30 秒自动刷新，签到/签退后即时更新

#### 🎨 UI 改进
- **自定义确认弹窗** — 替代原生 `confirm()`，支持 primary/danger/warning 三种样式
- **NavBar 移动端适配** — 窄屏自动折叠为汉堡菜单，优化移动端体验
- **暗色模式清理** — 移除无效的暗色模式代码，统一全局样式变量

#### 🏗️ 代码重构
- **公共函数提取** — `formatTime`、`formatDateTime` 提取到 `utils/format.js`
- **CSV 导出工具** — 提取通用 `exportCSV` 到 `utils/export.js`
- **通用 Modal 组件** — 抽取 `BaseModal` 组件，统一弹窗样式
- **Admin 页面拆分** — 1100 行拆分为 Users/Seats/Attendance 三个子组件
- **清理脚手架残留** — 删除 Vite 默认样式和未使用的 HelloWorld 组件

### 2026-05-31

#### ✨ 新增功能
- **临时离开功能** — 支持临时离开，限时 30 分钟内返回
- **出勤详情页面** — 可查看每日签到/签退时间记录
- **出勤统计实时更新** — 今日出勤数据实时显示，无需等到次日00:05
- **开发规范文档** — 添加 `DEVELOPMENT_RULES.md`，避免重复性 bug

#### 🐛 Bug 修复
- **时区问题** — 修复前端时间显示偏差 8 小时的问题
- **二维码 URL** — 修复二维码使用 localhost 的问题，支持自动检测服务器地址
- **登录重定向** — 修复登录后无法返回扫码页面的问题

#### 🎨 UI 改进
- **临时离开按钮** — 改为蓝色边框样式，与签退按钮（橙色）区分
- **确认提示优化** — 临时离开确认框显示详细规则说明
- **状态显示统一** — 临时离开中状态改为蓝色主题

## 开发规范

项目开发必须遵守 [开发规范文档](DEVELOPMENT_RULES.md) 中的规则，包括：

1. **时间处理规范** — 时区处理、API 返回格式
2. **URL/地址处理规范** — 禁止硬编码、自动检测
3. **状态保存规范** — 路由守卫、登录重定向
4. **API 响应规范** — 错误格式、时间字段
5. **前端路由规范** — 权限检查、守卫逻辑
6. **环境配置规范** — 配置文件结构

提交代码前请对照检查清单！
