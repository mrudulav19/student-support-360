export interface AppConfig {
  supabaseUrl: string
  supabaseKey: string
  apiUrl: string
}

export function readConfig(): { config: AppConfig | null; missing: string[] } {
  const supabaseUrl = import.meta.env.VITE_SUPABASE_URL?.trim() ?? ''
  const supabaseKey =
    (import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY ?? import.meta.env.VITE_SUPABASE_ANON_KEY ?? '').trim()
  const apiUrl = (import.meta.env.VITE_API_URL?.trim() || 'http://localhost:8000').replace(/\/$/, '')
  const missing: string[] = []
  if (!supabaseUrl) missing.push('VITE_SUPABASE_URL')
  if (!supabaseKey) missing.push('VITE_SUPABASE_PUBLISHABLE_KEY (or VITE_SUPABASE_ANON_KEY)')
  return { config: missing.length ? null : { supabaseUrl, supabaseKey, apiUrl }, missing }
}
