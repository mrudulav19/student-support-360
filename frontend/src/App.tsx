import { BrowserRouter } from 'react-router'
import { AuthProvider } from './auth/AuthProvider'
import { AppRoutes } from './AppRoutes'
import { readConfig } from './lib/env'

function ConfigMissing({ missing }: { missing: string[] }) {
  return (
    <div className="mx-auto mt-24 max-w-lg rounded-xl border border-amber-200 bg-amber-50 p-6 text-sm text-amber-900">
      <h1 className="text-lg font-semibold">Configuration needed</h1>
      <p className="mt-2">Copy <code>frontend/.env.example</code> to <code>frontend/.env</code> and set:</p>
      <ul className="mt-2 list-disc pl-5">
        {missing.map((name) => (
          <li key={name}>
            <code>{name}</code>
          </li>
        ))}
      </ul>
      <p className="mt-2">Then restart <code>npm run dev</code>.</p>
    </div>
  )
}

export default function App() {
  const { config, missing } = readConfig()
  if (!config) return <ConfigMissing missing={missing} />
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  )
}
