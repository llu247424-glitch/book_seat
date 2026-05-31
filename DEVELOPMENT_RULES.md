# 开发规范文档

> 本项目必须遵守的开发规则，避免重复出现已解决的 bug。
>
> 最后更新：2026-05-31

---

## 目录

1. [时间处理规范](#1-时间处理规范)
2. [URL/地址处理规范](#2-url地址处理规范)
3. [状态保存规范](#3-状态保存规范)
4. [API 响应规范](#4-api-响应规范)
5. [前端路由规范](#5-前端路由规范)
6. [环境配置规范](#6-环境配置规范)
7. [代码检查清单](#7-代码检查清单)

---

## 1. 时间处理规范

### 问题背景

后端使用 `datetime.utcnow()` 存储 UTC 时间，但 `DateTime` 字段没有时区信息，导致前端显示时间偏差 8 小时。

### 规则

#### 1.1 后端时间存储

```python
# ✗ 错误 - 没有时区信息
check_in_time = Column(DateTime, default=datetime.utcnow)

# ✓ 正确 - 使用带时区的 DateTime
check_in_time = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
```

#### 1.2 API 返回时间格式

```python
# ✗ 错误 - 返回无时区的时间字符串
return {"check_in_time": session.check_in_time}  # "2026-05-31T08:00:00"

# ✓ 正确 - 确保返回 ISO 8601 格式带时区
return {"check_in_time": session.check_in_time.isoformat()}  # "2026-05-31T08:00:00+00:00"
```

#### 1.3 前端时间解析

```javascript
// ✗ 错误 - 直接解析可能丢失时区
const d = new Date(dt)

// ✓ 正确 - 确保添加 Z 后缀表示 UTC
const utcStr = dt.endsWith('Z') ? dt : dt + 'Z'
const d = new Date(utcStr)

// ✓ 或者使用更安全的方式
const d = new Date(dt.includes('Z') ? dt : dt + 'Z')
```

#### 1.4 时间显示函数模板

```javascript
function formatDateTime(dt) {
  if (!dt) return ''
  // 确保正确解析 UTC 时间
  const utcStr = dt.endsWith('Z') ? dt : dt + 'Z'
  const d = new Date(utcStr)
  return d.toLocaleString('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit'
  })
}
```

### 检查点

- [ ] 所有 `DateTime` 字段是否使用 `timezone=True`？
- [ ] 所有时间计算是否使用 `datetime.now(timezone.utc)`？
- [ ] 前端所有时间解析是否处理了时区？

---

## 2. URL/地址处理规范

### 问题背景

二维码生成使用硬编码的 `localhost:5173`，导致服务器部署后二维码无法访问。

### 规则

#### 2.1 禁止硬编码地址

```python
# ✗ 错误 - 硬编码地址
BASE_URL = "http://localhost:5173"
url = "http://localhost:8000/api/..."

# ✓ 正确 - 使用环境变量或自动检测
BASE_URL = os.getenv("BASE_URL", "http://localhost:5173")
```

#### 2.2 URL 生成策略

```python
def get_base_url(request: Request) -> str:
    """
    获取基础 URL，优先级：
    1. 环境变量 BASE_URL（如果不是默认值）
    2. 请求头 X-Forwarded-*（支持反向代理）
    3. 请求的 host
    """
    configured_url = os.getenv("BASE_URL")

    # 如果设置了环境变量且不是默认值，使用环境变量
    if configured_url and configured_url != "http://localhost:5173":
        return configured_url

    # 支持反向代理
    scheme = request.headers.get("x-forwarded-proto", request.url.scheme)
    host = request.headers.get("x-forwarded-host", request.headers.get("host", "localhost"))

    return f"{scheme}://{host}"
```

#### 2.3 前端 URL 配置

```javascript
// ✗ 错误 - 硬编码 API 地址
const api = axios.create({ baseURL: 'http://localhost:8000' })

// ✓ 正确 - 使用相对路径或环境变量
const api = axios.create({ baseURL: import.meta.env.VITE_API_URL || '' })
```

### 检查点

- [ ] 是否有硬编码的 `localhost` 或 IP 地址？
- [ ] URL 生成是否支持环境变量覆盖？
- [ ] 是否支持反向代理场景（X-Forwarded-*）？

---

## 3. 状态保存规范

### 问题背景

用户未登录时访问受保护页面，登录后跳转到首页而非原页面。

### 规则

#### 3.1 路由守卫保存状态

```javascript
router.beforeEach((to, from, next) => {
  const token = localStorage.getItem('token')

  if (to.meta.requiresAuth && !token) {
    // ✓ 保存完整路径（包括查询参数）
    localStorage.setItem('redirectAfterLogin', to.fullPath)
    next('/login')
  } else {
    next()
  }
})
```

#### 3.2 API 拦截器保存状态

```javascript
api.interceptors.response.use(
  response => response,
  error => {
    if (error.response?.status === 401) {
      // ✓ Token 过期时也要保存当前路径
      const currentPath = router.currentRoute.value.fullPath
      if (currentPath !== '/login') {
        localStorage.setItem('redirectAfterLogin', currentPath)
      }
      localStorage.removeItem('token')
      router.push('/login')
    }
    return Promise.reject(error)
  }
)
```

#### 3.3 登录后恢复状态

```javascript
async function handleLogin() {
  try {
    await auth.login(username.value, password.value)

    // ✓ 登录后跳转到原页面
    const redirect = localStorage.getItem('redirectAfterLogin') || '/'
    localStorage.removeItem('redirectAfterLogin')
    router.push(redirect)
  } catch (e) {
    // 错误处理...
  }
}
```

#### 3.4 表单数据保存（可选）

```javascript
// 对于重要的表单，可以临时保存到 sessionStorage
function saveFormDraft(key, data) {
  sessionStorage.setItem(key, JSON.stringify(data))
}

function loadFormDraft(key) {
  const data = sessionStorage.getItem(key)
  return data ? JSON.parse(data) : null
}
```

### 检查点

- [ ] 路由守卫是否保存了完整路径（包括查询参数）？
- [ ] API 401 拦截器是否也保存了当前路径？
- [ ] 登录后是否正确恢复了跳转路径？

---

## 4. API 响应规范

### 规则

#### 4.1 错误响应格式

```python
# ✓ 统一错误响应格式
class ErrorResponse(BaseModel):
    detail: str
    code: str = "ERROR"

# 使用示例
raise HTTPException(
    status_code=400,
    detail="座位已被占用"
)
```

#### 4.2 成功响应格式

```python
# ✓ 列表响应
@app.get("/api/items")
def get_items():
    return items  # 直接返回数组

# ✓ 单个对象响应
@app.get("/api/items/{id}")
def get_item(id: int):
    return item  # 直接返回对象

# ✓ 带消息的响应
@app.post("/api/items")
def create_item():
    return {"message": "创建成功", "id": new_id}
```

#### 4.3 时间字段格式

```python
# ✓ Pydantic 模型中定义时间字段
from datetime import datetime
from pydantic import BaseModel

class SessionOut(BaseModel):
    id: int
    check_in_time: datetime  # 自动序列化为 ISO 8601
    check_out_time: Optional[datetime] = None

    class Config:
        from_attributes = True
```

#### 4.4 分页响应格式

```python
# ✓ 分页响应
class PaginatedResponse(BaseModel):
    items: list
    total: int
    page: int
    page_size: int
```

### 检查点

- [ ] 错误响应是否使用统一格式？
- [ ] 时间字段是否使用 `datetime` 类型？
- [ ] 列表接口是否需要分页？

---

## 5. 前端路由规范

### 规则

#### 5.1 路由定义

```javascript
const routes = [
  {
    path: '/checkin',
    name: 'CheckIn',
    component: () => import('../views/CheckIn.vue'),
    meta: {
      requiresAuth: true,  // 需要登录
      title: '签到'        // 页面标题
    }
  },
  {
    path: '/admin',
    name: 'Admin',
    component: () => import('../views/Admin.vue'),
    meta: {
      requiresAuth: true,
      requiresAdmin: true,  // 需要管理员权限
      title: '管理后台'
    }
  }
]
```

#### 5.2 路由守卫

```javascript
router.beforeEach((to, from, next) => {
  // 设置页面标题
  document.title = to.meta.title || '默认标题'

  const token = localStorage.getItem('token')
  const user = JSON.parse(localStorage.getItem('user') || '{}')

  // 检查登录状态
  if (to.meta.requiresAuth && !token) {
    localStorage.setItem('redirectAfterLogin', to.fullPath)
    return next('/login')
  }

  // 检查管理员权限
  if (to.meta.requiresAdmin && user.role !== 'admin') {
    return next('/')
  }

  next()
})
```

#### 5.3 退出登录清理

```javascript
function logout() {
  // ✓ 清理所有相关状态
  localStorage.removeItem('token')
  localStorage.removeItem('user')
  // 注意：不要清理 redirectAfterLogin，可能需要保留
  router.push('/login')
}
```

### 检查点

- [ ] 受保护路由是否设置了 `requiresAuth`？
- [ ] 管理页面是否设置了 `requiresAdmin`？
- [ ] 路由守卫是否处理了所有权限情况？

---

## 6. 环境配置规范

### 规则

#### 6.1 环境变量文件结构

```
project/
├── .env.example      # 示例文件，提交到 git
├── .env              # 实际配置，不提交到 git
├── .env.development  # 开发环境配置
├── .env.production   # 生产环境配置
└── .gitignore        # 忽略 .env 文件
```

#### 6.2 .env.example 模板

```bash
# 数据库配置
DATABASE_URL=sqlite:///./lab_attendance.db
# DATABASE_URL=postgresql://user:pass@localhost/dbname

# 安全配置
SECRET_KEY=your-secret-key-here

# 服务配置
BASE_URL=http://your-server-address:port
FRONTEND_URL=http://your-frontend-address:port

# 其他配置
COOLDOWN_MINUTES=1
VALID_ATTENDANCE_MINUTES=180
```

#### 6.3 配置读取

```python
import os
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

# ✓ 读取配置，提供默认值
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./lab_attendance.db")
SECRET_KEY = os.getenv("SECRET_KEY")
BASE_URL = os.getenv("BASE_URL", "http://localhost:5173")

# ✓ 必填配置检查
if not SECRET_KEY:
    import warnings
    warnings.warn("SECRET_KEY not set, using random key")
    SECRET_KEY = secrets.token_urlsafe(32)
```

#### 6.4 .gitignore 配置

```gitignore
# 环境配置
.env
.env.local
.env.*.local

# 数据库
*.db
*.sqlite

# 日志
*.log
```

### 检查点

- [ ] 是否提供了 `.env.example` 文件？
- [ ] 敏感信息是否在 `.gitignore` 中？
- [ ] 所有配置项是否有默认值和说明？

---

## 7. 代码检查清单

每次提交代码前，必须检查以下项目：

### 时间相关

- [ ] 后端时间字段使用 `DateTime(timezone=True)`
- [ ] 时间计算使用 `datetime.now(timezone.utc)`
- [ ] 前端时间解析处理了时区问题

### URL 相关

- [ ] 没有硬编码 `localhost` 或 IP 地址
- [ ] URL 生成支持环境变量配置
- [ ] 支持反向代理场景

### 状态相关

- [ ] 路由跳转前保存了必要状态
- [ ] Token 过期时保存了当前路径
- [ ] 登录后正确恢复了跳转路径

### API 相关

- [ ] 错误响应使用统一格式
- [ ] 时间字段使用 `datetime` 类型
- [ ] 敏感接口有权限检查

### 配置相关

- [ ] 配置项有默认值
- [ ] 敏感信息不在代码中硬编码
- [ ] 更新了 `.env.example` 文件

---

## 附录：常见问题快速解决

### 问题 1：时间显示偏差 8 小时

**原因**：前端解析 UTC 时间时没有添加 `Z` 后缀

**解决**：
```javascript
const utcStr = dt.endsWith('Z') ? dt : dt + 'Z'
const d = new Date(utcStr)
```

### 问题 2：二维码显示 localhost

**原因**：`BASE_URL` 环境变量未设置

**解决**：设置环境变量或使用自动检测机制

### 问题 3：登录后跳转到首页

**原因**：Token 过期时未保存当前路径

**解决**：在 API 401 拦截器中保存路径

---

## 文档维护

- 本文档由项目维护者更新
- 遇到新的重复性 bug 时，必须更新本文档
- 代码审查时必须检查是否符合本文档规范

---

*文档版本：1.0*
*创建日期：2026-05-31*
