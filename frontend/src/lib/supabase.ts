import { createClient, type SupabaseClient } from '@supabase/supabase-js'
import { readConfig } from './env'

let client: SupabaseClient | null = null

export function getSupabase(): SupabaseClient {
  if (!client) {
    const { config, missing } = readConfig()
    if (!config) throw new Error(`Missing configuration: ${missing.join(', ')}`)
    client = createClient(config.supabaseUrl, config.supabaseKey, {
      auth: { persistSession: true, autoRefreshToken: true, detectSessionInUrl: true },
    })
  }
  return client
}
