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

export function createBio(ask: () => Promise<Result<unknown>>) {
  const bio = shallowRef<Bio>({ state: 'reading' })
  return {
    bio,
    async read() {
      bio.value = { state: 'reading' }
      bio.value = bioOf(await ask())
    },
  }
}
