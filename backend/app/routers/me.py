from fastapi import APIRouter, Depends

from app.auth import CurrentUser, get_current_user, get_db
from app.db import Database
from app.schemas import Me, StudentRecord, TeacherRecord, UpdateMe

router = APIRouter(prefix="/me", tags=["me"])

PROFILE_SQL = "select id, email, full_name, role, created_at from public.profiles where id = %s"


def _load_me(conn, user_id) -> Me:  # noqa: ANN001
    profile = conn.execute(PROFILE_SQL, (user_id,)).fetchone()
    me = Me(**profile)
    if me.role == "student":
        row = conn.execute(
            "select id, student_code, department, semester, enrollment_year, account_status::text"
            " from public.students where profile_id = %s",
            (user_id,),
        ).fetchone()
        me.student = StudentRecord(**row) if row else None
    elif me.role == "teacher":
        row = conn.execute(
            "select id, employee_code, department, designation from public.teachers where profile_id = %s",
            (user_id,),
        ).fetchone()
        me.teacher = TeacherRecord(**row) if row else None
    return me


@router.get("", response_model=Me)
def read_me(user: CurrentUser = Depends(get_current_user), db: Database = Depends(get_db)) -> Me:
    with db.as_user(user.claims) as conn:
        return _load_me(conn, user.id)


@router.patch("", response_model=Me)
def update_me(
    body: UpdateMe, user: CurrentUser = Depends(get_current_user), db: Database = Depends(get_db)
) -> Me:
    with db.as_user(user.claims) as conn:
        conn.execute("update public.profiles set full_name = %s where id = %s", (body.full_name, user.id))
        return _load_me(conn, user.id)
