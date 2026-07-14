from database import SessionLocal, Base, engine
from models import User
from auth import hash_password

Base.metadata.create_all(bind=engine)

db = SessionLocal()

try:
    user = db.query(User).filter(User.username == "admin").first()

    if user:
        user.name = "管理员"
        user.password_hash = hash_password("admin123")
        user.role = "superadmin"
        print("已重置管理员账号：admin / admin123")
    else:
        user = User(
            username="admin",
            name="管理员",
            password_hash=hash_password("admin123"),
            role="superadmin"
        )
        db.add(user)
        print("已创建管理员账号：admin / admin123")

    db.commit()

finally:
    db.close()