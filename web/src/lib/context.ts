// What the context bar measures: the share of the model's context window
// that the open session uses, from the two numbers of its last reply. The
// provider's own compaction is off, so the share grows until the memory is
// updated (docs/theophilus.md, 5.4).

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
