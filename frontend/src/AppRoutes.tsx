import { Route, Routes } from 'react-router'
import { HomeRedirect, PublicOnly, RequireAuth, RequireRole } from './auth/guards'
import { AppLayout } from './components/AppLayout'
import { AdminDashboard } from './pages/admin/AdminDashboard'
import { UserManagementPage } from './pages/admin/UserManagementPage'
import { LoginPage } from './pages/LoginPage'
import { ProfilePage } from './pages/ProfilePage'
import { SignupPage } from './pages/SignupPage'
import { NotFoundPage, UnauthorizedPage } from './pages/StatusPages'
import { StudentDashboard } from './pages/student/StudentDashboard'
import { CourseRosterPage } from './pages/teacher/CourseRosterPage'
import { TeacherDashboard } from './pages/teacher/TeacherDashboard'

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
          </Route>
          <Route element={<RequireRole roles={['teacher']} />}>
            <Route path="/teacher" element={<TeacherDashboard />} />
            <Route path="/teacher/courses/:courseId" element={<CourseRosterPage />} />
          </Route>
          <Route element={<RequireRole roles={['student']} />}>
            <Route path="/student" element={<StudentDashboard />} />
          </Route>
        </Route>
      </Route>

      <Route path="/unauthorized" element={<UnauthorizedPage />} />
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  )
}
