import { createContext, useContext } from 'react'
import type { Session } from '@supabase/supabase-js'
import type { Me } from '../types'

export type AuthStatus = 'loading' | 'signedOut' | 'signedIn' | 'error'

export interface SignUpResult {
  needsEmailConfirmation: boolean
}

export interface AuthContextValue {
  status: AuthStatus
  session: Session | null
  profile: Me | null
  error: string | null
  signIn: (email: string, password: string) => Promise<void>
  signUp: (fullName: string, email: string, password: string) => Promise<SignUpResult>
  signOut: () => Promise<void>
  refreshProfile: () => Promise<void>
}

export const AuthContext = createContext<AuthContextValue | null>(null)

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext)
  if (!value) throw new Error('useAuth must be used inside <AuthProvider>')
  return value
}
