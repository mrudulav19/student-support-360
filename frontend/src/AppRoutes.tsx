import { Navigate, Route, Routes, useParams } from 'react-router'
import { HomeRedirect, PublicOnly, RequireAuth, RequireRole } from './auth/guards'
import { AppLayout } from './components/AppLayout'
import { AdminDashboard } from './pages/admin/AdminDashboard'
import { UserManagementPage } from './pages/admin/UserManagementPage'
import { AnalyticsPage } from './pages/analytics/AnalyticsPage'
import { StudentDashboardPage } from './pages/analytics/StudentDashboardPage'
import { InterventionsPage } from './pages/warnings/InterventionsPage'
import { StudentWarningPage } from './pages/warnings/StudentWarningPage'
import { WarningSettingsPage } from './pages/warnings/WarningSettingsPage'
import { WarningsPage } from './pages/warnings/WarningsPage'
import { AssignmentPage } from './pages/academics/AssignmentPage'
import { ExamPage } from './pages/academics/ExamPage'
import { CourseDetailPage } from './pages/courses/CourseDetailPage'
import { CoursesPage } from './pages/courses/CoursesPage'
import { SemestersPage } from './pages/courses/SemestersPage'
import { MyAssignmentsPage, MyAttendancePage, MyExamsPage } from './pages/student/MyRecordsPages'
import { StudentDirectoryPage } from './pages/students/StudentDirectoryPage'
import { StudentProfilePage } from './pages/students/StudentProfilePage'
import { LoginPage } from './pages/LoginPage'
import { ProfilePage } from './pages/ProfilePage'
import { SignupPage } from './pages/SignupPage'
import { NotFoundPage, UnauthorizedPage } from './pages/StatusPages'
import { StudentDashboard } from './pages/student/StudentDashboard'
import { TeacherDashboard } from './pages/teacher/TeacherDashboard'

function LegacyRosterRedirect() {
  const { courseId = '' } = useParams()
  return <Navigate to={`/courses/${courseId}`} replace />
}

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<PublicOnly />}>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/signup" element={<SignupPage />} />
      </Route>

      <Route element={<RequireAuth />}>
        <Route index element={<HomeRedirect />} />
        <Route element={<AppLayout />}>
          <Route path="/profile" element={<ProfilePage />} />
          <Route element={<RequireRole roles={['admin']} />}>
            <Route path="/admin" element={<AdminDashboard />} />
            <Route path="/admin/users" element={<UserManagementPage />} />
            <Route path="/semesters" element={<SemestersPage />} />
            <Route path="/analytics" element={<AnalyticsPage />} />
          </Route>
          <Route element={<RequireRole roles={['teacher']} />}>
            <Route path="/teacher" element={<TeacherDashboard />} />
            <Route path="/teacher/courses/:courseId" element={<LegacyRosterRedirect />} />
          </Route>
          <Route element={<RequireRole roles={['admin', 'teacher']} />}>
            <Route path="/students" element={<StudentDirectoryPage />} />
            <Route path="/courses" element={<CoursesPage />} />
            <Route path="/courses/:courseId" element={<CourseDetailPage />} />
            <Route path="/assignments/:assignmentId" element={<AssignmentPage />} />
            <Route path="/exams/:examId" element={<ExamPage />} />
            <Route path="/students/:studentId/dashboard" element={<StudentDashboardPage />} />
            <Route path="/warnings" element={<WarningsPage />} />
            <Route path="/warnings/settings" element={<WarningSettingsPage />} />
            <Route path="/warnings/students/:studentId" element={<StudentWarningPage />} />
            <Route path="/interventions" element={<InterventionsPage />} />
          </Route>
          <Route path="/students/:studentId" element={<StudentProfilePage />} />
          <Route element={<RequireRole roles={['student']} />}>
            <Route path="/student" element={<StudentDashboard />} />
            <Route path="/my/assignments" element={<MyAssignmentsPage />} />
            <Route path="/my/attendance" element={<MyAttendancePage />} />
            <Route path="/my/exams" element={<MyExamsPage />} />
          </Route>
        </Route>
      </Route>

      <Route path="/unauthorized" element={<UnauthorizedPage />} />
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  )
}
