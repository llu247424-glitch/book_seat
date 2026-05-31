import os
import uuid
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
from auth import require_admin

router = APIRouter(tags=["logo"])

UPLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "uploads")
ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".svg", ".webp"}
MAX_FILE_SIZE = 2 * 1024 * 1024  # 2MB

# 支持的 MIME 类型映射
CONTENT_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".svg": "image/svg+xml",
    ".webp": "image/webp",
}


def _find_logo_file() -> str | None:
    """查找 uploads 目录下的 logo 文件，返回完整路径或 None"""
    if not os.path.isdir(UPLOAD_DIR):
        return None
    for f in os.listdir(UPLOAD_DIR):
        if f.startswith("logo."):
            ext = os.path.splitext(f)[1].lower()
            if ext in ALLOWED_EXTENSIONS:
                return os.path.join(UPLOAD_DIR, f)
    return None


@router.get("/api/logo")
def get_logo():
    """获取 Logo 图片（无需登录）"""
    logo_path = _find_logo_file()
    if not logo_path:
        raise HTTPException(status_code=404, detail="Logo not found")
    ext = os.path.splitext(logo_path)[1].lower()
    return FileResponse(logo_path, media_type=CONTENT_TYPES.get(ext, "image/png"))


@router.post("/api/admin/logo")
async def upload_logo(file: UploadFile = File(...), current_user=Depends(require_admin)):
    """上传 Logo（仅管理员）"""
    # 校验文件类型
    ext = os.path.splitext(file.filename)[1].lower() if file.filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"不支持的文件类型，仅支持: {', '.join(ALLOWED_EXTENSIONS)}")

    # 校验文件大小
    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="文件大小不能超过 2MB")

    # 确保目录存在
    os.makedirs(UPLOAD_DIR, exist_ok=True)

    # 删除旧的 logo 文件
    old_logo = _find_logo_file()
    if old_logo:
        os.remove(old_logo)

    # 保存新文件
    filename = f"logo{ext}"
    filepath = os.path.join(UPLOAD_DIR, filename)
    with open(filepath, "wb") as f:
        f.write(content)

    return {"message": "Logo 上传成功", "filename": filename}


@router.delete("/api/admin/logo")
def delete_logo(current_user=Depends(require_admin)):
    """删除 Logo（仅管理员）"""
    logo_path = _find_logo_file()
    if not logo_path:
        raise HTTPException(status_code=404, detail="Logo 不存在")
    os.remove(logo_path)
    return {"message": "Logo 已删除"}
