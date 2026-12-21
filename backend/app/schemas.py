from datetime import date as Date
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)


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


# ---------------------------------------------------------------------------
# Milestone 2: academic records
# ---------------------------------------------------------------------------
AccountStatus = Literal["active", "inactive", "suspended", "graduated"]
TermStatus = Literal["upcoming", "active", "completed"]
SubmissionStatus = Literal["not_submitted", "submitted", "late", "graded"]
AttendanceStatus = Literal["present", "absent", "leave"]

ShortText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=200)]
StudentCode = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z0-9-]{2,30}$")]
CourseCode = Annotated[
    str,
    BeforeValidator(lambda v: v.strip().upper() if isinstance(v, str) else v),
    StringConstraints(pattern=r"^[A-Z0-9-]{2,20}$"),
]
Marks = Annotated[Decimal, Field(ge=0, le=1000, max_digits=6, decimal_places=2)]
MaxMarks = Annotated[Decimal, Field(gt=0, le=1000, max_digits=6, decimal_places=2)]
Semester = Annotated[int, Field(ge=1, le=12)]
Year = Annotated[int, Field(ge=1990, le=2100)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --- students --------------------------------------------------------------
class StudentCreate(Strict):
    student_code: StudentCode | None = None
    full_name: FullName
    email: EmailStr
    program: Annotated[str, StringConstraints(strip_whitespace=True, max_length=160)] = ""
    department: ShortText = ""
    semester: Semester | None = None
    enrollment_year: Year | None = None
    account_status: AccountStatus = "active"


class StudentUpdate(Strict):
    student_code: StudentCode | None = None
    full_name: FullName | None = None
    email: EmailStr | None = None
    program: Annotated[str, StringConstraints(strip_whitespace=True, max_length=160)] | None = None
    department: ShortText | None = None
    semester: Semester | None = None
    enrollment_year: Year | None = None
    account_status: AccountStatus | None = None


class StudentListItem(BaseModel):
    id: UUID
    student_code: str
    full_name: str
    email: str | None
    program: str
    department: str
    semester: int | None
    enrollment_year: int | None
    account_status: str
    has_account: bool


class EnrolledCourse(BaseModel):
    id: UUID
    code: str
    title: str
    teacher_name: str | None
    enrollment_status: str


class AcademicSummary(BaseModel):
    total_assignments: int
    submitted_assignments: int
    missing_assignments: int
    late_submissions: int
    assignment_average: float | None
    attendance_sessions: int
    present: int
    absent: int
    leave: int
    attendance_percentage: float | None
    exams_taken: int
    exam_average: float | None


class StudentDetail(StudentListItem):
    courses: list[EnrolledCourse]
    summary: AcademicSummary
    can_edit: bool


# --- terms & courses -------------------------------------------------------
class TermIn(Strict):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)]
    start_date: Date
    end_date: Date
    status: TermStatus = "upcoming"

    @model_validator(mode="after")
    def check_dates(self) -> "TermIn":
        if self.end_date <= self.start_date:
            raise ValueError("End date must be after the start date")
        return self


class Term(BaseModel):
    id: UUID
    name: str
    start_date: Date
    end_date: Date
    status: str
    course_count: int = 0


class CourseIn(Strict):
    code: CourseCode
    title: Title
    department: ShortText = ""
    semester: Semester | None = None
    credits: Annotated[int, Field(ge=0, le=30)] = 3
    teacher_id: UUID | None = None
    term_id: UUID | None = None


class CourseUpdate(Strict):
    code: CourseCode | None = None
    title: Title | None = None
    department: ShortText | None = None
    semester: Semester | None = None
    credits: Annotated[int, Field(ge=0, le=30)] | None = None
    teacher_id: UUID | None = None
    term_id: UUID | None = None


class Course(BaseModel):
    id: UUID
    code: str
    title: str
    department: str
    semester: int | None
    credits: int
    teacher_id: UUID | None
    teacher_name: str | None
    term_id: UUID | None
    term_name: str | None
    enrolled_count: int
    can_manage: bool = False


class TeacherOption(BaseModel):
    id: UUID
    full_name: str
    email: str
    department: str
    designation: str


class EnrollRequest(Strict):
    student_ids: Annotated[list[UUID], Field(min_length=1, max_length=500)]


class RosterStudent(BaseModel):
    student_id: UUID
    student_code: str
    full_name: str
    email: str | None
    semester: int | None
    account_status: str
    enrollment_status: str


# --- assignments -----------------------------------------------------------
class AssignmentIn(Strict):
    title: Title
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=4000)] = ""
    max_marks: MaxMarks
    due_at: datetime

    @field_validator("due_at")
    @classmethod
    def needs_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("Include a timezone in the deadline")
        return value


class AssignmentUpdate(Strict):
    title: Title | None = None
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=4000)] | None = None
    max_marks: MaxMarks | None = None
    due_at: datetime | None = None


class Assignment(BaseModel):
    id: UUID
    course_id: UUID
    course_code: str
    title: str
    description: str
    max_marks: float
    due_at: datetime
    enrolled: int = 0
    submitted: int = 0
    late: int = 0
    graded: int = 0
    missing: int = 0
    average_percentage: float | None = None


class SubmissionIn(Strict):
    status: SubmissionStatus
    submitted_at: datetime | None = None
    marks_obtained: Marks | None = None
    teacher_comments: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = ""

    @model_validator(mode="after")
    def check_marks(self) -> "SubmissionIn":
        if self.status == "graded" and self.marks_obtained is None:
            raise ValueError("Enter marks obtained to mark a submission as graded")
        if self.status == "not_submitted" and self.marks_obtained is not None:
            raise ValueError("A submission that was not submitted cannot have marks")
        return self


class Submission(BaseModel):
    student_id: UUID
    student_code: str
    full_name: str
    status: str
    submitted_at: datetime | None
    is_late: bool
    marks_obtained: float | None
    percentage: float | None
    teacher_comments: str


class AssignmentDetail(Assignment):
    submissions: list[Submission]
    can_manage: bool


class StudentAssignment(BaseModel):
    id: UUID
    course_id: UUID
    course_code: str
    course_title: str
    title: str
    max_marks: float
    due_at: datetime
    status: str
    is_missing: bool
    is_late: bool
    submitted_at: datetime | None
    marks_obtained: float | None
    percentage: float | None
    teacher_comments: str


# --- attendance ------------------------------------------------------------
class AttendanceEntry(Strict):
    student_id: UUID
    status: AttendanceStatus
    remarks: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] = ""


class AttendanceSheetIn(Strict):
    date: Date
    records: Annotated[list[AttendanceEntry], Field(min_length=1, max_length=500)]


class AttendanceSheetRow(BaseModel):
    student_id: UUID
    student_code: str
    full_name: str
    status: str | None
    remarks: str


class AttendanceSheet(BaseModel):
    date: Date
    rows: list[AttendanceSheetRow]


class AttendanceStudentSummary(BaseModel):
    student_id: UUID
    student_code: str
    full_name: str
    present: int
    absent: int
    leave: int
    percentage: float | None


class AttendanceDay(BaseModel):
    date: Date
    present: int
    absent: int
    leave: int


class CourseAttendance(BaseModel):
    students: list[AttendanceStudentSummary]
    history: list[AttendanceDay]


class StudentAttendanceRecord(BaseModel):
    date: Date
    course_id: UUID
    course_code: str
    status: str
    remarks: str


class StudentCourseAttendance(BaseModel):
    course_id: UUID
    course_code: str
    course_title: str
    present: int
    absent: int
    leave: int
    percentage: float | None


class StudentAttendance(BaseModel):
    overall_percentage: float | None
    courses: list[StudentCourseAttendance]
    records: list[StudentAttendanceRecord]


# --- exams -----------------------------------------------------------------
class ExamIn(Strict):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
    max_marks: MaxMarks
    exam_date: Date


class ExamUpdate(Strict):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)] | None = None
    max_marks: MaxMarks | None = None
    exam_date: Date | None = None


class Exam(BaseModel):
    id: UUID
    course_id: UUID
    course_code: str
    subject: str
    name: str
    max_marks: float
    exam_date: Date
    results_entered: int = 0
    enrolled: int = 0
    average_percentage: float | None = None


class ResultIn(Strict):
    marks_obtained: Marks
    remarks: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] = ""


class ExamResultRow(BaseModel):
    student_id: UUID
    student_code: str
    full_name: str
    marks_obtained: float | None
    percentage: float | None
    remarks: str


class ExamDetail(Exam):
    results: list[ExamResultRow]
    can_manage: bool


class StudentExamResult(BaseModel):
    exam_id: UUID
    course_id: UUID
    course_code: str
    subject: str
    name: str
    exam_date: Date
    max_marks: float
    marks_obtained: float | None
    percentage: float | None
    remarks: str


# ---------------------------------------------------------------------------
# Milestone 3: dashboard analytics
# ---------------------------------------------------------------------------


class FilterCourse(BaseModel):
    id: UUID
    code: str
    title: str
    term_id: UUID | None


class FilterTerm(BaseModel):
    id: UUID
    name: str


class AnalyticsFilters(BaseModel):
    courses: list[FilterCourse]
    terms: list[FilterTerm]


class UpcomingDeadline(BaseModel):
    assignment_id: UUID
    title: str
    course_code: str
    due_at: datetime
    max_marks: float
    status: str


class AssignmentPoint(BaseModel):
    assignment_id: UUID
    title: str
    course_code: str
    due_at: datetime
    status: str
    percentage: float | None


class AttendancePoint(BaseModel):
    week_start: Date
    present: int
    absent: int
    leave: int
    percentage: float | None


class ExamPoint(BaseModel):
    exam_id: UUID
    name: str
    course_code: str
    exam_date: Date
    percentage: float


class ProgressPoint(BaseModel):
    week_start: Date
    assignment_average: float | None
    exam_average: float | None
    attendance_percentage: float | None
    overall: float | None


class ActivityItem(BaseModel):
    kind: Literal["graded", "submitted", "late", "missing", "exam", "absent"]
    date: Date
    course_code: str
    text: str


PerformanceBand = Literal["good", "satisfactory", "needs_improvement"]


class StudentDashboard(BaseModel):
    filters: AnalyticsFilters
    summary: AcademicSummary
    overall_performance: float | None
    performance_band: PerformanceBand | None
    upcoming: list[UpcomingDeadline]
    assignment_chart: list[AssignmentPoint]
    attendance_trend: list[AttendancePoint]
    exam_chart: list[ExamPoint]
    progress: list[ProgressPoint]
    recent_activity: list[ActivityItem]


class ClassStats(BaseModel):
    total_students: int
    assignment_average: float | None
    attendance_average: float | None
    exam_average: float | None
    overall_average: float | None
    missing_assignments: int
    students_with_missing: int
    late_submissions: int
    submission_rate: float | None
    students_requiring_attention: int


class StudentPerformance(BaseModel):
    student_id: UUID
    full_name: str
    student_code: str
    course_codes: str
    assignment_average: float | None
    attendance_percentage: float | None
    exam_average: float | None
    missing_assignments: int
    late_submissions: int
    overall_performance: float | None
    performance_band: PerformanceBand | None
    warning_category: Literal["on_track", "needs_attention", "support_recommended"] | None
    reasons: list[str]


class MissingByAssignment(BaseModel):
    assignment_id: UUID
    title: str
    course_code: str
    due_at: datetime
    missing: int
    expected: int


class ClassAssignmentPoint(BaseModel):
    assignment_id: UUID
    title: str
    course_code: str
    due_at: datetime
    average: float | None
    submission_rate: float | None


class ClassExamPoint(BaseModel):
    exam_id: UUID
    name: str
    course_code: str
    exam_date: Date
    average: float | None
    highest: float | None
    lowest: float | None
    results_entered: int
    expected: int


class TeachingDashboard(BaseModel):
    filters: AnalyticsFilters
    stats: ClassStats
    students: list[StudentPerformance]
    missing_by_assignment: list[MissingByAssignment]
    assignment_chart: list[ClassAssignmentPoint]
    attendance_trend: list[AttendancePoint]
    exam_chart: list[ClassExamPoint]
    progress: list[ProgressPoint]
    recent_activity: list[ActivityItem]


# ---------------------------------------------------------------------------
# Milestone 4: early warnings and interventions
# ---------------------------------------------------------------------------

WarningCategory = Literal["on_track", "needs_attention", "support_recommended"]
InterventionStatus = Literal["pending", "in_progress", "follow_up_scheduled", "resolved"]


class WarningIndicator(BaseModel):
    code: str
    area: Literal["assignments", "attendance", "exams"]
    points: int
    reason: str


class WarningSettings(BaseModel):
    attendance_threshold: float
    attendance_severe: float
    min_attendance_sessions: int
    recent_days: int
    repeated_absences: int
    missing_assignments: int
    missing_assignments_severe: int
    late_submissions: int
    assignment_benchmark: float
    exam_benchmark: float
    min_results: int
    decline_points: float
    needs_attention_score: int
    support_recommended_score: int
    support_min_areas: int
    updated_at: datetime
    can_edit: bool = False


Percent = Annotated[float, Field(ge=0, le=100)]
SmallCount = Annotated[int, Field(ge=1, le=50)]


class WarningSettingsIn(Strict):
    attendance_threshold: Percent
    attendance_severe: Percent
    min_attendance_sessions: Annotated[int, Field(ge=1, le=100)]
    recent_days: Annotated[int, Field(ge=3, le=90)]
    repeated_absences: SmallCount
    missing_assignments: SmallCount
    missing_assignments_severe: SmallCount
    late_submissions: SmallCount
    assignment_benchmark: Percent
    exam_benchmark: Percent
    min_results: Annotated[int, Field(ge=1, le=20)]
    decline_points: Annotated[float, Field(ge=1, le=100)]
    needs_attention_score: SmallCount
    support_recommended_score: SmallCount
    support_min_areas: Annotated[int, Field(ge=1, le=3)]

    @model_validator(mode="after")
    def check_order(self) -> "WarningSettingsIn":
        if self.attendance_severe > self.attendance_threshold:
            raise ValueError("The serious attendance level must not be above the attendance threshold")
        if self.missing_assignments_severe < self.missing_assignments:
            raise ValueError("The serious missing-assignment count must be at least the normal one")
        if self.support_recommended_score <= self.needs_attention_score:
            raise ValueError("The Support Recommended score must be higher than the Needs Attention score")
        return self


class InterventionSummary(BaseModel):
    open_count: int
    latest_status: InterventionStatus | None
    next_follow_up: Date | None


class StudentWarningRow(BaseModel):
    student_id: UUID
    full_name: str
    student_code: str
    course_codes: str
    category: WarningCategory
    score: int
    indicators: list[WarningIndicator]
    metrics: dict
    evaluated_at: datetime
    changed_at: datetime
    acknowledged_at: datetime | None
    acknowledged_by_name: str | None
    interventions: InterventionSummary


class WarningCounts(BaseModel):
    on_track: int = 0
    needs_attention: int = 0
    support_recommended: int = 0


class WarningList(BaseModel):
    counts: WarningCounts
    students: list[StudentWarningRow]
    filters: AnalyticsFilters


class WarningHistoryItem(BaseModel):
    id: UUID
    category: WarningCategory
    previous_category: WarningCategory | None
    score: int
    indicators: list[WarningIndicator]
    created_at: datetime
    acknowledged_at: datetime | None
    acknowledged_by_name: str | None


class InterventionNote(BaseModel):
    id: UUID
    body: str
    status_change: InterventionStatus | None
    author_name: str | None
    created_at: datetime


class Intervention(BaseModel):
    id: UUID
    student_id: UUID
    student_name: str | None = None
    student_code: str | None = None
    title: str
    status: InterventionStatus
    follow_up_date: Date | None
    created_by_name: str | None
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None
    notes: list[InterventionNote] = []


NoteText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]


class InterventionIn(Strict):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=200)]
    status: InterventionStatus = "pending"
    follow_up_date: Date | None = None
    note: NoteText | None = None

    @model_validator(mode="after")
    def follow_up_needs_date(self) -> "InterventionIn":
        if self.status == "follow_up_scheduled" and self.follow_up_date is None:
            raise ValueError("Choose a follow-up date to schedule a follow-up")
        return self


class InterventionUpdate(Strict):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=200)] | None = None
    status: InterventionStatus | None = None
    follow_up_date: Date | None = None
    note: NoteText | None = None


class InterventionNoteIn(Strict):
    body: NoteText


class StudentWarningDetail(BaseModel):
    student_id: UUID
    full_name: str
    student_code: str
    category: WarningCategory
    score: int
    indicators: list[WarningIndicator]
    metrics: dict
    suggested_actions: list[str]
    evaluated_at: datetime
    changed_at: datetime
    acknowledged_at: datetime | None
    acknowledged_by_name: str | None
    history: list[WarningHistoryItem]
    interventions: list[Intervention]
    settings: WarningSettings


class StudentFocusItem(BaseModel):
    area: Literal["assignments", "attendance", "exams"]
    text: str


class StudentCheckIn(BaseModel):
    """A student's own, gentle view of the early-warning result: no category label, score or staff notes."""

    status: Literal["on_track", "check_in"]
    headline: str
    message: str
    focus: list[StudentFocusItem]
    tips: list[str]
    evaluated_at: datetime
