import { describe, expect, it } from 'vitest'
import { normalizeSupabaseUrl } from '../lib/env'

describe('normalizeSupabaseUrl', () => {
  it.each(['https://abc.supabase.co', 'https://abc.supabase.co/', 'https://abc.supabase.co/rest/v1/', ' https://abc.supabase.co/auth/v1 '])(
    'cleans %s',
    (raw) => expect(normalizeSupabaseUrl(raw)).toBe('https://abc.supabase.co'),
  )
})
