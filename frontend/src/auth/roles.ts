import type { Role } from '../types'

export const ROLE_HOME: Record<Role, string> = {
  admin: '/admin',
  teacher: '/teacher',
  student: '/student',
}

export function homeFor(role: Role | undefined | null): string {
  return role ? ROLE_HOME[role] : '/login'
}
