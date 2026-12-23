// The agent's bio: the profile the memory keeps of the agent, read from
// GET /api/agent-profile, Markdown as the memory writes it. Its body is
// untrusted, so bioOf() shapes it.
//
// createBio() holds one reading of it for the part that draws it
// (AgentBio), through one function that reads it, given it, and nothing
// else of the App. How it stands:
// - `reading`, while the answer is on its way;
// - `drawn`, with its text;
// - `none`, while the memory keeps no profile of the agent;
// - `failed`, with why: the memory is unavailable, the server gave no
//   answer, or anything else. read() then reads it again.
// open() reads it for what is about to open and show it, and resolves when
// that may open: once the answer is in, so that it opens whole, or
// OPENS_WITHIN milliseconds after, whichever comes first. Asked again
// before then, it reads nothing more and resolves with the first. close()
// lets go of the bio, and of a reading on its way, whose answer is passed
// over.

import { shallowRef } from 'vue'
import type { Result } from './api'

export type BioFailure = 'memory' | 'unreachable' | 'failed'
export type Bio = { state: 'reading' } | { state: 'drawn'; text: string } | { state: 'none' } | { state: 'failed'; why: BioFailure }

// How an answer of the route stands. A profile of white space alone has
// nothing to draw, and is none.
export function bioOf(result: Result<unknown>): Bio {
  if (!result.ok) return { state: 'failed', why: result.kind === 'unreachable' ? 'unreachable' : result.error === 'memory_unavailable' ? 'memory' : 'failed' }
  const given = result.data
  const profile = given !== null && typeof given === 'object' ? (given as Record<string, unknown>).profile : undefined
  if (profile === null || (typeof profile === 'string' && !profile.trim())) return { state: 'none' }
  return typeof profile === 'string' ? { state: 'drawn', text: profile } : { state: 'failed', why: 'failed' }
}

// The longest a press waits for the bio's answer before what shows it opens
// without it, in milliseconds.
export const OPENS_WITHIN = 400

export function createBio(ask: () => Promise<Result<unknown>>) {
  const reading = shallowRef<Bio>({ state: 'reading' })
  // The number of the latest reading: an answer to an earlier one is passed
  // over. And the opening that waits, if one does.
  let latest = 0
  let opening: Promise<void> | null = null

  function close() {
    latest += 1
    opening = null
    reading.value = { state: 'reading' }
  }
  async function read() {
    close()
    const mine = latest
    const found = bioOf(await ask())
    if (mine === latest) reading.value = found
  }
  function open() {
    if (opening) return opening
    const mine = Promise.race([read(), new Promise<void>((resolve) => setTimeout(resolve, OPENS_WITHIN))]).finally(() => {
      if (opening === mine) opening = null
    })
    opening = mine
    return mine
  }
  return { reading, read, open, close }
}
export type BioReading = ReturnType<typeof createBio>
