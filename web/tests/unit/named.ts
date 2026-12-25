// The names as the App holds them, once the server has given them:
// confirmed, with no photo, and with no pause between a reply's messages,
// so that a test waits for no message unless the pause is what it holds and
// it says so.

import type { Names } from '../../src/lib/api'

export function named(given: Partial<Names> = {}): Names {
  return { confirmed: true, agent: 'Rowan', user: 'Ines', photo: null, paced_bubbles: false, ...given }
}
