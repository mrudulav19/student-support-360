"""Early warnings and interventions (Milestone 4).

Teachers see the students in their own courses; administrators see everyone.
Students have no access: warnings and intervention notes are staff records.
"""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from psycopg import Connection

from app.analytics import _filters
from app.auth import CurrentUser, get_db, require_roles
from app.db import Database
from app.routers.common import not_found, require_row
from app.schemas import (
    Intervention,
    InterventionIn,
    InterventionNote,
    InterventionNoteIn,
    InterventionUpdate,
    Role,
    StudentCheckIn,
    StudentWarningDetail,
    WarningCounts,
    WarningHistoryItem,
    WarningList,
    WarningSettings,
    WarningSettingsIn,
)
from app.warnings import load_settings, refresh, student_check_in, suggestions

router = APIRouter(tags=["warnings"])
StaffUser = Annotated[CurrentUser, Depends(require_roles(Role.ADMIN, Role.TEACHER))]
StudentUser = Annotated[CurrentUser, Depends(require_roles(Role.STUDENT))]
AdminUser = Annotated[CurrentUser, Depends(require_roles(Role.ADMIN))]
Category = Literal["on_track", "needs_attention", "support_recommended"]

# Students this user supports: a teacher's active students, or every active student for an administrator.
SCOPE_SQL = """
select s.id
from public.students s
where public.student_record_active(s.profile_id)
  and s.account_status = 'active'
  and exists (
    select 1 from public.enrollments e
    join public.courses c on c.id = e.course_id
    where e.student_id = s.id and e.status = 'active'
      and (%(admin)s or c.teacher_id = public.my_teacher_id())
      and (%(course)s::uuid is null or c.id = %(course)s::uuid)
  )
"""


def _refresh_scope(db: Database, ids: list[UUID]) -> None:
    """Evaluate the students about to be shown, so deadlines that just passed count immediately."""
    if ids:
        with db.system() as conn:
            refresh(conn, ids)


def _settings(conn: Connection, user: CurrentUser) -> WarningSettings:
    row = require_row(conn.execute("select * from public.warning_settings where id").fetchone(), "Warning settings")
    return WarningSettings(**row, can_edit=user.role == Role.ADMIN)


def _ensure_supported(conn: Connection, student_id: UUID) -> None:
    row = conn.execute("select public.can_support_student(%s) as ok", (student_id,)).fetchone()
    exists = conn.execute("select 1 from public.students where id = %s", (student_id,)).fetchone()
    if exists is None or not row["ok"]:
        raise not_found("Student")


def _interventions(conn: Connection, where: str, params: dict) -> list[Intervention]:
    rows = conn.execute(
        f"""
        select i.id, i.student_id, s.full_name as student_name, s.student_code, i.title, i.status::text as status,
               i.follow_up_date, nullif(p.full_name, '') as created_by_name, i.created_at, i.updated_at, i.resolved_at
        from public.interventions i
        join public.students s on s.id = i.student_id
        left join public.profiles p on p.id = i.created_by
        where {where}
        order by (i.status = 'resolved'), i.follow_up_date nulls last, i.created_at desc
        """,
        params,
    ).fetchall()
    ids = [r["id"] for r in rows]
    notes: dict[UUID, list[InterventionNote]] = {i: [] for i in ids}
    if ids:
        for n in conn.execute(
            """
            select n.id, n.intervention_id, n.body, n.status_change::text as status_change,
                   nullif(p.full_name, '') as author_name, n.created_at
            from public.intervention_notes n
            left join public.profiles p on p.id = n.created_by
            where n.intervention_id = any(%s::uuid[])
            order by n.created_at
            """,
            (ids,),
        ).fetchall():
            notes[n.pop("intervention_id")].append(InterventionNote(**n))
    return [Intervention(**r, notes=notes[r["id"]]) for r in rows]


# ---------------------------------------------------------------------------- warnings
@router.get("/warnings", response_model=WarningList)
def list_warnings(
    user: StaffUser,
    category: Annotated[Category | None, Query()] = None,
    course_id: Annotated[UUID | None, Query()] = None,
    db: Database = Depends(get_db),
) -> WarningList:
    admin = user.role == Role.ADMIN
    with db.as_user(user.claims) as conn:
        if course_id and not conn.execute("select public.can_manage_course(%s) as ok", (course_id,)).fetchone()["ok"]:
            raise not_found("Course")
        ids = [r["id"] for r in conn.execute(SCOPE_SQL, {"admin": admin, "course": course_id}).fetchall()]
    _refresh_scope(db, ids)
    with db.as_user(user.claims) as conn:
        rows = conn.execute(
            """
            select w.student_id, s.full_name, s.student_code, w.category::text as category, w.score, w.indicators,
                   w.metrics, w.evaluated_at, w.changed_at, w.acknowledged_at,
                   nullif(ap.full_name, '') as acknowledged_by_name,
                   coalesce((select string_agg(distinct c.code, ', ' order by c.code)
                             from public.enrollments e join public.courses c on c.id = e.course_id
                             where e.student_id = s.id and e.status = 'active'
                               and (%(admin)s or c.teacher_id = public.my_teacher_id())), '') as course_codes,
                   (select count(*) from public.interventions i
                     where i.student_id = s.id and i.status <> 'resolved') as open_count,
                   (select i.status::text from public.interventions i
                     where i.student_id = s.id order by i.updated_at desc limit 1) as latest_status,
                   (select min(i.follow_up_date) from public.interventions i
                     where i.student_id = s.id and i.status <> 'resolved') as next_follow_up
            from public.student_warnings w
            join public.students s on s.id = w.student_id
            left join public.profiles ap on ap.id = w.acknowledged_by
            where w.student_id = any(%(ids)s::uuid[])
            order by case w.category when 'support_recommended' then 0 when 'needs_attention' then 1 else 2 end,
                     w.score desc, s.full_name
            """,
            {"ids": ids, "admin": admin},
        ).fetchall()
        filters = _filters(conn, "(%(admin)s or c.teacher_id = public.my_teacher_id())", {"admin": admin})
    counts = WarningCounts()
    students = []
    for r in rows:
        setattr(counts, r["category"], getattr(counts, r["category"]) + 1)
        if category and r["category"] != category:
            continue
        summary = {k: r.pop(k) for k in ("open_count", "latest_status", "next_follow_up")}
        students.append({**r, "interventions": summary})
    return WarningList(counts=counts, students=students, filters=filters)


def _detail(db: Database, user: CurrentUser, student_id: UUID) -> StudentWarningDetail:
    with db.as_user(user.claims) as conn:
        _ensure_supported(conn, student_id)
    _refresh_scope(db, [student_id])
    with db.as_user(user.claims) as conn:
        row = require_row(
            conn.execute(
                """
                select w.student_id, s.full_name, s.student_code, w.category::text as category, w.score, w.indicators,
                       w.metrics, w.evaluated_at, w.changed_at, w.acknowledged_at,
                       nullif(ap.full_name, '') as acknowledged_by_name
                from public.student_warnings w
                join public.students s on s.id = w.student_id
                left join public.profiles ap on ap.id = w.acknowledged_by
                where w.student_id = %s
                """,
                (student_id,),
            ).fetchone(),
            "Warning",
        )
        history = conn.execute(
            """
            select h.id, h.category::text as category, h.previous_category::text as previous_category, h.score,
                   h.indicators, h.created_at, h.acknowledged_at, nullif(p.full_name, '') as acknowledged_by_name
            from public.warning_history h
            left join public.profiles p on p.id = h.acknowledged_by
            where h.student_id = %s
            order by h.created_at desc
            limit 50
            """,
            (student_id,),
        ).fetchall()
        interventions = _interventions(conn, "i.student_id = %(sid)s", {"sid": student_id})
        settings = _settings(conn, user)
    return StudentWarningDetail(
        **row,
        suggested_actions=suggestions(row["category"], row["indicators"]),
        history=[WarningHistoryItem(**h) for h in history],
        interventions=interventions,
        settings=settings,
    )


@router.get("/warnings/students/{student_id}", response_model=StudentWarningDetail)
def student_warning(student_id: UUID, user: StaffUser, db: Database = Depends(get_db)) -> StudentWarningDetail:
    return _detail(db, user, student_id)


@router.post("/warnings/students/{student_id}/acknowledge", response_model=StudentWarningDetail)
def acknowledge(student_id: UUID, user: StaffUser, db: Database = Depends(get_db)) -> StudentWarningDetail:
    _detail(db, user, student_id)  # checks access and makes sure the warning is current
    with db.as_user(user.claims) as conn:
        conn.execute("select public.acknowledge_warning(%s)", (student_id,))
    return _detail(db, user, student_id)


@router.get("/warnings/me", response_model=StudentCheckIn)
def my_check_in(user: StudentUser, db: Database = Depends(get_db)) -> StudentCheckIn:
    """The student's own check-in. Students cannot read the warning tables (RLS), so this endpoint
    reads only the caller's own row on the engine's connection and returns a redacted, gentle summary."""
    with db.as_user(user.claims) as conn:
        sid = conn.execute("select public.my_student_id() as id").fetchone()["id"]
    if sid is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No student record is linked to this account")
    with db.system() as conn:
        refresh(conn, [sid])
        row = conn.execute(
            "select category::text as category, indicators, metrics, evaluated_at from public.student_warnings"
            " where student_id = %s",
            (sid,),
        ).fetchone()
        settings = load_settings(conn)
    return StudentCheckIn(
        **student_check_in(row["category"], row["indicators"], row["metrics"], settings),
        evaluated_at=row["evaluated_at"],
    )


# ---------------------------------------------------------------------------- settings
@router.get("/warnings/settings", response_model=WarningSettings)
def get_settings(user: StaffUser, db: Database = Depends(get_db)) -> WarningSettings:
    with db.as_user(user.claims) as conn:
        return _settings(conn, user)


@router.put("/warnings/settings", response_model=WarningSettings)
def update_settings(body: WarningSettingsIn, user: AdminUser, db: Database = Depends(get_db)) -> WarningSettings:
    data = body.model_dump()
    assignments = ", ".join(f"{k} = %({k})s" for k in data)
    with db.as_user(user.claims) as conn:
        conn.execute(
            f"update public.warning_settings set {assignments}, updated_at = now(), updated_by = auth.uid() where id",
            data,
        )
        settings = _settings(conn, user)
    with db.system() as conn:  # thresholds changed: re-evaluate everyone
        refresh(conn)
    return settings


# ---------------------------------------------------------------------------- interventions
@router.get("/interventions", response_model=list[Intervention])
def list_interventions(
    user: StaffUser,
    status_filter: Annotated[
        Literal["open", "pending", "in_progress", "follow_up_scheduled", "resolved"] | None, Query(alias="status")
    ] = "open",
    db: Database = Depends(get_db),
) -> list[Intervention]:
    where, params = "true", {}
    if status_filter == "open":
        where = "i.status <> 'resolved'"
    elif status_filter:
        where, params = "i.status = %(status)s", {"status": status_filter}
    with db.as_user(user.claims) as conn:
        return _interventions(conn, where, params)


def _one(conn: Connection, intervention_id: UUID) -> Intervention:
    found = _interventions(conn, "i.id = %(id)s", {"id": intervention_id})
    if not found:
        raise not_found("Intervention")
    return found[0]


@router.post("/students/{student_id}/interventions", response_model=Intervention, status_code=status.HTTP_201_CREATED)
def create_intervention(
    student_id: UUID, body: InterventionIn, user: StaffUser, db: Database = Depends(get_db)
) -> Intervention:
    with db.as_user(user.claims) as conn:
        _ensure_supported(conn, student_id)
        latest = conn.execute(
            "select id from public.warning_history where student_id = %s order by created_at desc limit 1", (student_id,)
        ).fetchone()
        row = conn.execute(
            "insert into public.interventions (student_id, title, status, follow_up_date, warning_id)"
            " values (%s, %s, %s, %s, %s) returning id",
            (student_id, body.title, body.status, body.follow_up_date, latest["id"] if latest else None),
        ).fetchone()
        if body.note:
            conn.execute(
                "insert into public.intervention_notes (intervention_id, body, status_change) values (%s, %s, %s)",
                (row["id"], body.note, body.status),
            )
        return _one(conn, row["id"])


@router.patch("/interventions/{intervention_id}", response_model=Intervention)
def update_intervention(
    intervention_id: UUID, body: InterventionUpdate, user: StaffUser, db: Database = Depends(get_db)
) -> Intervention:
    data = body.model_dump(exclude_unset=True)
    note = data.pop("note", None)
    with db.as_user(user.claims) as conn:
        current = _one(conn, intervention_id)
        status_value = data.get("status", current.status)
        follow_up = data["follow_up_date"] if "follow_up_date" in data else current.follow_up_date
        if status_value == "follow_up_scheduled" and follow_up is None:
            raise HTTPException(status_code=422, detail="Choose a follow-up date to schedule a follow-up")
        if data:
            sets = ", ".join(f"{k} = %({k})s" for k in data)
            conn.execute(f"update public.interventions set {sets} where id = %(id)s", {**data, "id": intervention_id})
        changed_status = data.get("status") if data.get("status") not in (None, current.status) else None
        if note or changed_status:
            conn.execute(
                "insert into public.intervention_notes (intervention_id, body, status_change) values (%s, %s, %s)",
                (intervention_id, note or "Status updated.", changed_status),
            )
        return _one(conn, intervention_id)


@router.post("/interventions/{intervention_id}/notes", response_model=Intervention, status_code=status.HTTP_201_CREATED)
def add_note(
    intervention_id: UUID, body: InterventionNoteIn, user: StaffUser, db: Database = Depends(get_db)
) -> Intervention:
    with db.as_user(user.claims) as conn:
        _one(conn, intervention_id)
        conn.execute(
            "insert into public.intervention_notes (intervention_id, body) values (%s, %s)", (intervention_id, body.body)
        )
        return _one(conn, intervention_id)
