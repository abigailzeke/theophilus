// What Settings says of a change that the server refused, or that it never
// answered, in the words its switches and permissions share.

import type { Result } from './api'
import { W } from './words'

export type Refused = Exclude<Result<unknown>, { ok: true }>

export function refusalWords(result: Refused): string {
  if (result.kind === 'unreachable') return W.settings.unreachable
  if (result.error === 'unknown_grant') return W.settings.unknown_grant
  if (result.error === 'settings_unreadable') return W.settings.settings_unreadable
  return W.settings.failed
}
