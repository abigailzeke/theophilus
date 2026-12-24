// The features on trial. The server's settings file turns each on, by its
// name, and no control of the App's does: the App is told which are on with
// the names, the first thing it reads as it starts, and each is off unless
// it is told.

import type { Names } from './api'

// A reply's bubbles drawn one at a time (lib/pace.ts).
export const PACED_BUBBLES = 'paced_bubbles'

export function featureOn(names: Names | null, feature: string): boolean {
  const on: unknown = names?.features
  return Array.isArray(on) && on.includes(feature)
}
