// What a meter of the account's usage shows, from its share in whole
// percent, or null while there is no reading to show: before a run of the
// provider has reported one, and once the last one's reset has passed.

import { W } from './words'

export interface UsageReading {
  value: number | null
  says: string
}

export function usageReading(percent: number | null): UsageReading {
  return { value: percent, says: percent === null ? W.top.usageNone : W.context.share(percent) }
}
