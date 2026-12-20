from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.auth import CurrentUser, get_db, require_roles
from app.db import Database
from app.schemas import AdminStats, Profile, Role, UpdateRole

router = APIRouter(prefix="/admin", tags=["admin"])
AdminUser = Annotated[CurrentUser, Depends(require_roles(Role.ADMIN))]


@router.get("/stats", response_model=AdminStats)
def stats(user: AdminUser, db: Database = Depends(get_db)) -> AdminStats:
    with db.as_user(user.claims) as conn:
        row = conn.execute(
            """
            select
              (select count(*) from public.profiles) as total_users,
              (select count(*) from public.profiles where role = 'admin') as admins,
              (select count(*) from public.profiles where role = 'teacher') as teachers,
              (select count(*) from public.students s where public.student_record_active(s.profile_id)) as students,
              (select count(*) from public.courses) as courses,
              (select count(*) from public.enrollments) as enrollments
            """
        ).fetchone()
    return AdminStats(**row)


@router.get("/users", response_model=list[Profile])
def list_users(
    user: AdminUser,
    db: Database = Depends(get_db),
    role: Role | None = None,
    search: Annotated[str | None, Query(max_length=100)] = None,
) -> list[Profile]:
    sql = "select id, email, full_name, role, created_at from public.profiles where true"
    params: list[object] = []
    if role:
        sql += " and role = %s"
        params.append(role.value)
    if search:
        sql += " and (full_name ilike %s or email ilike %s)"
        pattern = f"%{search.strip()}%"
        params += [pattern, pattern]
    sql += " order by created_at desc limit 500"
    with db.as_user(user.claims) as conn:
        return [Profile(**r) for r in conn.execute(sql, params).fetchall()]


@router.patch("/users/{user_id}/role", response_model=Profile)
def update_role(user_id: UUID, body: UpdateRole, user: AdminUser, db: Database = Depends(get_db)) -> Profile:
    if user_id == user.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="You cannot change your own role")
    with db.as_user(user.claims) as conn:
        row = conn.execute(
            "update public.profiles set role = %s where id = %s"
            " returning id, email, full_name, role, created_at",
            (body.role.value, user_id),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return Profile(**row)
