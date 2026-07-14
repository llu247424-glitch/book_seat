import io
import unittest
from datetime import datetime, timedelta

from fastapi import HTTPException
from starlette.datastructures import UploadFile
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from database import Base
from models import AttendanceGroup, CheckInSession, GroupMember, Seat, User
from routers.admin import change_user_role
from routers.teacher import (
    _get_owned_student,
    bind_existing_student,
    bind_existing_students_batch,
    group_seat_status,
    import_students,
    list_available_students,
    remove_student,
)
from schemas import BatchGroupMemberAdd


class TeacherGroupScopeTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine)
        self.db = sessionmaker(bind=engine)()

        self.teacher_a = User(username="teacher-a", name="老师A", password_hash="x", role="teacher")
        self.teacher_b = User(username="teacher-b", name="老师B", password_hash="x", role="teacher")
        self.student_a = User(username="student-a", name="学生A", password_hash="x", role="user")
        self.student_b = User(username="student-b", name="学生B", password_hash="x", role="user")
        self.superadmin = User(username="root", name="总管理员", password_hash="x", role="superadmin")
        self.db.add_all([self.teacher_a, self.teacher_b, self.student_a, self.student_b, self.superadmin])
        self.db.flush()

        self.group_a = AttendanceGroup(name="A组", teacher_id=self.teacher_a.id)
        self.group_b = AttendanceGroup(name="B组", teacher_id=self.teacher_b.id)
        self.db.add_all([self.group_a, self.group_b])
        self.db.flush()
        self.db.add_all([
            GroupMember(group_id=self.group_a.id, student_id=self.student_a.id),
            GroupMember(group_id=self.group_b.id, student_id=self.student_b.id),
        ])
        self.db.commit()

    def tearDown(self):
        self.db.close()

    def test_teacher_can_access_own_student(self):
        student = _get_owned_student(self.db, self.teacher_a.id, self.student_a.id)
        self.assertEqual(student.id, self.student_a.id)

    def test_teacher_cannot_access_other_group_student(self):
        with self.assertRaises(HTTPException) as context:
            _get_owned_student(self.db, self.teacher_a.id, self.student_b.id)
        self.assertEqual(context.exception.status_code, 404)

    def test_student_can_only_belong_to_one_group(self):
        self.db.add(GroupMember(group_id=self.group_b.id, student_id=self.student_a.id))
        with self.assertRaises(IntegrityError):
            self.db.commit()
        self.db.rollback()

    def test_remove_student_only_removes_membership(self):
        remove_student(self.student_a.id, self.teacher_a, self.db)
        self.assertIsNotNone(self.db.query(User).filter(User.id == self.student_a.id).first())
        self.assertIsNone(
            self.db.query(GroupMember).filter(GroupMember.student_id == self.student_a.id).first()
        )

    def test_promoting_student_to_teacher_creates_group_and_removes_membership(self):
        change_user_role(self.student_a.id, "teacher", self.superadmin, self.db)
        self.assertIsNone(
            self.db.query(GroupMember).filter(GroupMember.student_id == self.student_a.id).first()
        )
        group = self.db.query(AttendanceGroup).filter(
            AttendanceGroup.teacher_id == self.student_a.id
        ).first()
        self.assertIsNotNone(group)

    def test_teacher_can_bind_an_unassigned_existing_student(self):
        unassigned = User(username="student-c", name="学生C", password_hash="x", role="user")
        self.db.add(unassigned)
        self.db.commit()
        bind_existing_student(unassigned.id, self.teacher_a, self.db)
        membership = self.db.query(GroupMember).filter(GroupMember.student_id == unassigned.id).first()
        self.assertEqual(membership.group_id, self.group_a.id)

    def test_available_students_excludes_students_in_any_group(self):
        unassigned = User(username="student-c", name="学生C", password_hash="x", role="user")
        self.db.add(unassigned)
        self.db.commit()
        available = list_available_students(self.teacher_a, self.db)
        self.assertEqual([student.id for student in available], [unassigned.id])

    def test_teacher_cannot_bind_student_from_another_group(self):
        with self.assertRaises(HTTPException) as context:
            bind_existing_student(self.student_b.id, self.teacher_a, self.db)
        self.assertEqual(context.exception.status_code, 400)

    def test_teacher_can_batch_bind_existing_students(self):
        students = [
            User(username="student-c", name="学生C", password_hash="x", role="user"),
            User(username="student-d", name="学生D", password_hash="x", role="user"),
        ]
        self.db.add_all(students)
        self.db.commit()
        result = bind_existing_students_batch(
            BatchGroupMemberAdd(student_ids=[students[0].id, students[1].id, self.student_b.id]),
            self.teacher_a,
            self.db,
        )
        self.assertEqual(result["added"], 2)
        self.assertEqual(result["skipped"], 1)

    def test_teacher_can_import_new_students_in_batch(self):
        content = "username,name,password\nstudent-c,学生C,123456\nstudent-d,学生D,abcdef\n"
        upload = UploadFile(filename="students.csv", file=io.BytesIO(content.encode("utf-8")))
        result = import_students(upload, self.teacher_a, self.db)
        self.assertEqual(result.success, 2)
        imported = self.db.query(User).filter(User.username.in_(["student-c", "student-d"])).all()
        self.assertEqual(len(imported), 2)
        self.assertTrue(all(student.group_membership.group_id == self.group_a.id for student in imported))

    def test_teacher_sees_current_seat_status_for_group_student(self):
        seat = Seat(name="A01", seat_type="shared", token="seat-a01")
        self.db.add(seat)
        self.db.flush()
        self.db.add(CheckInSession(
            user_id=self.student_a.id,
            seat_id=seat.id,
            check_in_time=datetime.utcnow() - timedelta(minutes=65),
        ))
        self.db.commit()
        result = group_seat_status(self.teacher_a, self.db)
        self.assertEqual(len(result), 1)
        self.assertTrue(result[0]["is_checked_in"])
        self.assertEqual(result[0]["seat_name"], "A01")
        self.assertGreaterEqual(result[0]["elapsed_minutes"], 65)


if __name__ == "__main__":
    unittest.main()
