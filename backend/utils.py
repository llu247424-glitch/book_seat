from datetime import datetime, date, timedelta

# 服务器时区偏移（UTC+8）
_SERVER_TZ_OFFSET = timedelta(hours=8)


def local_now() -> datetime:
    """返回服务器本地时间（UTC+8）"""
    return datetime.utcnow() + _SERVER_TZ_OFFSET


def local_today() -> date:
    """返回服务器今天的日期"""
    return local_now().date()


def local_today_start_utc() -> datetime:
    """返回服务器本地今天零点对应的 UTC 时间"""
    local_midnight = local_now().replace(hour=0, minute=0, second=0, microsecond=0)
    return local_midnight - _SERVER_TZ_OFFSET
