import { Link } from 'react-router'
import { ShieldAlert, SearchX } from 'lucide-react'
import { useAuth } from '../auth/context'
import { homeFor } from '../auth/roles'

function StatusPage({ icon: Icon, title, text }: { icon: typeof ShieldAlert; title: string; text: string }) {
  const { profile } = useAuth()
  return (
    <div className="flex min-h-full flex-col items-center justify-center px-4 py-16 text-center">
      <Icon className="h-10 w-10 text-slate-400" aria-hidden />
      <h1 className="mt-4 text-xl font-semibold">{title}</h1>
      <p className="mt-1 max-w-sm text-sm text-slate-500">{text}</p>
      <Link to={profile ? homeFor(profile.role) : '/login'} className="mt-6 text-sm font-medium text-indigo-600 hover:text-indigo-700">
        {profile ? 'Go to my dashboard' : 'Go to sign in'}
      </Link>
    </div>
  )
}

export function UnauthorizedPage() {
  return <StatusPage icon={ShieldAlert} title="Access denied" text="Your account does not have permission to view this page." />
}

export function NotFoundPage() {
  return <StatusPage icon={SearchX} title="Page not found" text="The page you were looking for does not exist." />
}
