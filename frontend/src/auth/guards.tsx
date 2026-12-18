import { Navigate, Outlet, useLocation } from 'react-router'
import { FullPageSpinner, Alert, Button } from '../components/ui'
import type { Role } from '../types'
import { useAuth } from './context'
import { homeFor } from './roles'

/** Requires a signed-in user with a loaded profile. */
export function RequireAuth() {
  const { status, profile, error, signOut, refreshProfile } = useAuth()
  const location = useLocation()

  if (status === 'loading') return <FullPageSpinner label="Checking your session" />
  if (status === 'error') {
    return (
      <div className="mx-auto mt-24 max-w-md space-y-4 px-4">
        <Alert tone="error" title="We couldn't load your account">
          {error}
        </Alert>
        <div className="flex gap-2">
          <Button onClick={() => void refreshProfile()}>Try again</Button>
          <Button variant="secondary" onClick={() => void signOut()}>
            Sign out
          </Button>
        </div>
      </div>
    )
  }
  if (status !== 'signedIn' || !profile) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />
  }
  return <Outlet />
}

/** Requires one of the given roles; other signed-in users are sent to /unauthorized. */
export function RequireRole({ roles }: { roles: Role[] }) {
  const { profile } = useAuth()
  if (!profile || !roles.includes(profile.role)) return <Navigate to="/unauthorized" replace />
  return <Outlet />
}

/** For /login and /signup: signed-in users go straight to their dashboard. */
export function PublicOnly() {
  const { status, profile } = useAuth()
  const location = useLocation()
  if (status === 'loading') return <FullPageSpinner label="Checking your session" />
  if (status === 'signedIn' && profile) {
    const from = (location.state as { from?: string } | null)?.from
    return <Navigate to={from && from !== '/' ? from : homeFor(profile.role)} replace />
  }
  return <Outlet />
}

export function HomeRedirect() {
  const { profile } = useAuth()
  return <Navigate to={homeFor(profile?.role)} replace />
}
