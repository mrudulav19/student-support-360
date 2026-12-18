from datetime import datetime
from enum import StrEnum
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StringConstraints


class Role(StrEnum):
    ADMIN = "admin"
    TEACHER = "teacher"
    STUDENT = "student"


FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class StudentRecord(BaseModel):
    id: UUID
    student_code: str
    department: str
    semester: int | None
    enrollment_year: int | None
    account_status: str


class TeacherRecord(BaseModel):
    id: UUID
    employee_code: str
    department: str
    designation: str


class Profile(BaseModel):
    id: UUID
    email: str
    full_name: str
    role: Role
    created_at: datetime


class Me(Profile):
    student: StudentRecord | None = None
    teacher: TeacherRecord | None = None


class UpdateMe(BaseModel):
    model_config = ConfigDict(extra="forbid")
    full_name: FullName


class UpdateRole(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Role


class AdminStats(BaseModel):
    total_users: int
    admins: int
    teachers: int
    students: int
    courses: int
    enrollments: int


class CourseSummary(BaseModel):
    id: UUID
    code: str
    title: str
    department: str
    semester: int | None
    credits: int
    teacher_name: str | None = None
    enrolled_count: int | None = None
    enrollment_status: str | None = None


class RosterEntry(BaseModel):
    student_id: UUID
    student_code: str
    full_name: str
    email: str
    semester: int | None
    account_status: str
    enrollment_status: str


class Health(BaseModel):
    status: str
    database: str
