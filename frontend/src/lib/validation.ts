const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

export function validateEmail(value: string): string | null {
  if (!value.trim()) return 'Email is required'
  return EMAIL.test(value.trim()) ? null : 'Enter a valid email address'
}

export function validatePassword(value: string): string | null {
  if (value.length < 8) return 'Use at least 8 characters'
  if (!/[A-Za-z]/.test(value) || !/\d/.test(value)) return 'Include at least one letter and one number'
  return null
}

export function validateFullName(value: string): string | null {
  const trimmed = value.trim()
  if (!trimmed) return 'Full name is required'
  if (trimmed.length > 120) return 'Keep the name under 120 characters'
  return null
}
