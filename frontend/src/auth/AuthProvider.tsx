import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import type { Session } from '@supabase/supabase-js'
import { ApiError, apiFetch } from '../lib/api'
import { getSupabase } from '../lib/supabase'
import type { Me } from '../types'
import { AuthContext, type AuthContextValue, type AuthStatus } from './context'

export function AuthProvider({ children }: { children: ReactNode }) {
  const supabase = getSupabase()
  const [session, setSession] = useState<Session | null>(null)
  const [profile, setProfile] = useState<Me | null>(null)
  const [status, setStatus] = useState<AuthStatus>('loading')
  const [error, setError] = useState<string | null>(null)

  const loadProfile = useCallback(async (next: Session | null) => {
    setSession(next)
    if (!next) {
      setProfile(null)
      setStatus('signedOut')
      return
    }
    try {
      setProfile(await apiFetch<Me>('/api/me'))
      setError(null)
      setStatus('signedIn')
    } catch (err) {
      setProfile(null)
      setError(err instanceof Error ? err.message : 'Could not load your profile')
      setStatus(err instanceof ApiError && err.status === 401 ? 'signedOut' : 'error')
    }
  }, [])

  useEffect(() => {
    let active = true
    supabase.auth.getSession().then(({ data }) => {
      if (active) void loadProfile(data.session)
    })
    const { data } = supabase.auth.onAuthStateChange((event, next) => {
      if (!active) return
      if (event === 'SIGNED_IN' || event === 'SIGNED_OUT' || event === 'USER_UPDATED') {
        // Defer so Supabase finishes its own state update before we call the API.
        setTimeout(() => {
          if (active) void loadProfile(next)
        }, 0)
      } else if (event === 'TOKEN_REFRESHED') {
        setSession(next)
      }
    })
    return () => {
      active = false
      data.subscription.unsubscribe()
    }
  }, [supabase, loadProfile])

  const value = useMemo<AuthContextValue>(
    () => ({
      status,
      session,
      profile,
      error,
      async signIn(email, password) {
        const { error: authError } = await supabase.auth.signInWithPassword({ email, password })
        if (authError) throw new Error(authError.message)
      },
      async signUp(fullName, email, password) {
        const { data, error: authError } = await supabase.auth.signUp({
          email,
          password,
          options: { data: { full_name: fullName }, emailRedirectTo: `${window.location.origin}/login` },
        })
        if (authError) throw new Error(authError.message)
        return { needsEmailConfirmation: !data.session }
      },
      async signOut() {
        await supabase.auth.signOut()
        setSession(null)
        setProfile(null)
        setStatus('signedOut')
      },
      async refreshProfile() {
        const { data } = await supabase.auth.getSession()
        await loadProfile(data.session)
      },
    }),
    [status, session, profile, error, supabase, loadProfile],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
