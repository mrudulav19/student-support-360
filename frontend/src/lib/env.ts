export interface AppConfig {
  supabaseUrl: string
  supabaseKey: string
  apiUrl: string
}

/** Accepts the project URL even when pasted with an API path such as /rest/v1/. */
export function normalizeSupabaseUrl(value: string): string {
  return value.trim().replace(/\/(rest|auth|storage|realtime|functions)\/v1\/?.*$/, '').replace(/\/+$/, '')
}

export function readConfig(): { config: AppConfig | null; missing: string[] } {
  const supabaseUrl = normalizeSupabaseUrl(import.meta.env.VITE_SUPABASE_URL ?? '')
  const supabaseKey =
    (import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY ?? import.meta.env.VITE_SUPABASE_ANON_KEY ?? '').trim()
  const apiUrl = (import.meta.env.VITE_API_URL?.trim() || 'http://localhost:8000').replace(/\/$/, '')
  const missing: string[] = []
  if (!supabaseUrl) missing.push('VITE_SUPABASE_URL')
  if (!supabaseKey) missing.push('VITE_SUPABASE_PUBLISHABLE_KEY (or VITE_SUPABASE_ANON_KEY)')
  return { config: missing.length ? null : { supabaseUrl, supabaseKey, apiUrl }, missing }
}
