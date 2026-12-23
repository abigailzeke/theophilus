// What the context bar measures: the share of the model's context window
// that the open session uses, from the two numbers of its last reply. The
// provider's own compaction is off, so the share grows until the memory is
// updated.

import { W } from './words'

export interface ContextNumbers {
  tokens: number | null
  window: number | null
}

// The bar's share, from 0 to 1, or null when the reply did not give both
// numbers.
export function contextShare(numbers: ContextNumbers): number | null {
  const { tokens, window } = numbers
  if (tokens === null || window === null || !(window > 0) || !(tokens >= 0)) return null
  return Math.min(1, tokens / window)
}

// The share, as the bar shows it: a whole percentage, or null.
export function contextPercent(numbers: ContextNumbers): number | null {
  const share = contextShare(numbers)
  return share === null ? null : Math.round(share * 100)
}

// Whether the context is half full, by the bar's rounded percentage. Then
// the bar and "Update now" turn amber, and the memory line asks for an
// update. It is built on contextPercent(), so a change to what the bar
// measures changes this too.
export function contextHalf(numbers: ContextNumbers | null): boolean {
  const percent = numbers ? contextPercent(numbers) : null
  return percent !== null && percent >= 50
}

// What a meter of the context shows. `value`: the percentage it reads
// out, or null when there is no share to show; `filled`: how much of it is
// filled, in percent, where a share above 0 that rounds below 1% still
// fills 1%; `says`: its percentage in words, or that there is no data.
export interface ContextReading {
  value: number | null
  filled: number
  says: string
}

// What a meter of a share known, from 0 to 1, shows.
export function shareReading(share: number): ContextReading & { value: number } {
  const percent = Math.round(share * 100)
  if (share > 0 && percent === 0) return { value: 0, filled: 1, says: W.context.little }
  return { value: percent, filled: percent, says: W.context.share(percent) }
}

export function contextReading(numbers: ContextNumbers | null): ContextReading {
  if (numbers === null) return { value: null, filled: 0, says: W.context.empty }
  const share = contextShare(numbers)
  return share === null ? { value: null, filled: 0, says: W.context.unknown } : shareReading(share)
}
