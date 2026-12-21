import { useState } from 'react'
import { NavLink, Outlet, useNavigate } from 'react-router'
import {
  BookOpen,
  AlertTriangle,
  BarChart3,
  BookOpenCheck,
  CalendarCheck,
  CalendarRange,
  ClipboardList,
  GraduationCap,
  HeartHandshake,
  LayoutDashboard,
  LogOut,
  Menu,
  UserCircle,
  Users,
  X,
  type LucideIcon,
} from 'lucide-react'
import { useAuth } from '../auth/context'
import type { Role } from '../types'
import { RoleBadge } from './ui'

interface NavItem {
  to: string
  label: string
  icon: LucideIcon
  end?: boolean
}

const NAV_ITEMS: Record<Role, NavItem[]> = {
  admin: [
    { to: '/admin', label: 'Dashboard', icon: LayoutDashboard, end: true },
    { to: '/analytics', label: 'Analytics', icon: BarChart3 },
    { to: '/warnings', label: 'Early warnings', icon: AlertTriangle },
    { to: '/interventions', label: 'Interventions', icon: HeartHandshake },
    { to: '/students', label: 'Students', icon: GraduationCap },
    { to: '/courses', label: 'Courses', icon: BookOpen },
    { to: '/semesters', label: 'Semesters', icon: CalendarRange },
    { to: '/admin/users', label: 'Users & roles', icon: Users },
  ],
  teacher: [
    { to: '/teacher', label: 'Dashboard', icon: LayoutDashboard },
    { to: '/warnings', label: 'Early warnings', icon: AlertTriangle },
    { to: '/interventions', label: 'Interventions', icon: HeartHandshake },
    { to: '/courses', label: 'My courses', icon: BookOpen },
    { to: '/students', label: 'My students', icon: GraduationCap },
  ],
  student: [
    { to: '/student', label: 'Dashboard', icon: LayoutDashboard, end: true },
    { to: '/my/assignments', label: 'Assignments', icon: ClipboardList },
    { to: '/my/attendance', label: 'Attendance', icon: CalendarCheck },
    { to: '/my/exams', label: 'Examinations', icon: BookOpenCheck },
  ],
}

export function AppLayout() {
  const { profile, signOut } = useAuth()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const [signingOut, setSigningOut] = useState(false)
  if (!profile) return null

  const items = [...NAV_ITEMS[profile.role], { to: '/profile', label: 'My profile', icon: UserCircle }]

  async function handleSignOut() {
    setSigningOut(true)
    await signOut()
    navigate('/login', { replace: true })
  }

  const nav = (
    <nav className="flex flex-1 flex-col gap-1" aria-label="Main">
      {items.map(({ to, label, icon: Icon, end }) => (
        <NavLink
          key={to}
          to={to}
          end={end}
          onClick={() => setOpen(false)}
          className={({ isActive }) =>
            `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition ${
              isActive ? 'bg-indigo-50 text-indigo-700' : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
            }`
          }
        >
          <Icon className="h-4 w-4" aria-hidden />
          {label}
        </NavLink>
      ))}
    </nav>
  )

  const footer = (
    <div className="border-t border-slate-200 pt-4">
      <div className="mb-3 px-1">
        <p className="truncate text-sm font-medium text-slate-900">{profile.full_name || profile.email}</p>
        <p className="truncate text-xs text-slate-500">{profile.email}</p>
        <div className="mt-1.5">
          <RoleBadge role={profile.role} />
        </div>
      </div>
      <button
        type="button"
        onClick={handleSignOut}
        disabled={signingOut}
        className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium text-slate-600 transition hover:bg-rose-50 hover:text-rose-700 disabled:opacity-60"
      >
        <LogOut className="h-4 w-4" aria-hidden />
        {signingOut ? 'Signing out…' : 'Sign out'}
      </button>
    </div>
  )

  const brand = (
    <div className="flex items-center gap-2 px-1">
      <div className="rounded-lg bg-indigo-600 p-1.5 text-white">
        <GraduationCap className="h-5 w-5" aria-hidden />
      </div>
      <span className="font-semibold tracking-tight">Student Support 360</span>
    </div>
  )

  return (
    <div className="flex min-h-full">
      <aside className="hidden w-64 shrink-0 flex-col gap-6 border-r border-slate-200 bg-white p-4 lg:flex">
        {brand}
        {nav}
        {footer}
      </aside>

      {open && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 bg-slate-900/40" onClick={() => setOpen(false)} aria-hidden />
          <aside className="relative flex h-full w-72 flex-col gap-6 bg-white p-4 shadow-xl">
            <div className="flex items-center justify-between">
              {brand}
              <button type="button" onClick={() => setOpen(false)} className="rounded p-1 text-slate-500" aria-label="Close menu">
                <X className="h-5 w-5" />
              </button>
            </div>
            {nav}
            {footer}
          </aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3 lg:hidden">
          {brand}
          <button type="button" onClick={() => setOpen(true)} className="rounded p-1 text-slate-600" aria-label="Open menu">
            <Menu className="h-5 w-5" />
          </button>
        </header>
        <main className="flex-1 px-4 py-6 sm:px-8 sm:py-8">
          <div className="mx-auto max-w-6xl">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  )
}
