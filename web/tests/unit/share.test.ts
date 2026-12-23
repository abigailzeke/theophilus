// The one function behind the share control and a document's card,
// shared(): on a coarse pointer where the browser can share a file of its
// type, it stops the link and hands the file to the share sheet, from the
// bytes it is given with nothing fetched and nothing kept, or from what
// it reads; anywhere else it leaves the link to open its new tab.

import { describe, expect, it } from 'vitest'
import type { AttachedFile } from '../../src/lib/files'
import { share, shared, sharingOf } from '../../src/lib/open'
import { attached } from './attached'

const PLAN: AttachedFile = attached({ id: 'a1b2c3d4e5f60718', name: 'plan.md', media_type: 'text/markdown', bytes: 11, width: null, height: null, direction: 'presented' })
const HILL: AttachedFile = attached({ id: '0718f6e5d4c3b2a1', name: 'hill.jpg', media_type: 'image/jpeg', bytes: 8, width: 1600, height: 1000, direction: 'sent' })

function device(shares: boolean) {
  const handed: Array<[string, string, number]> = []
  const nav = { canShare: () => shares, share: async ({ files }: { files: File[] }) => void handed.push(...files.map((file): [string, string, number] => [file.name, file.type, file.size])) } as unknown as Navigator
  const reads: string[] = []
  const fetcher = (async (input: string) => {
    reads.push(input)
    return new Response('JPEG bytes')
  }) as unknown as typeof fetch
  return { nav, handed, reads, fetcher }
}
const press = () => new MouseEvent('click', { cancelable: true })

describe('the share control', () => {
  it('shares on a coarse pointer where the browser can share the file, and opens a new tab anywhere else', () => {
    expect([sharingOf(PLAN, device(true).nav, true), sharingOf(PLAN, device(true).nav, false), sharingOf(PLAN, device(false).nav, true), sharingOf(PLAN, {} as Navigator, true)]).toEqual(['share', 'tab', 'tab', 'tab'])
  })

  it('leaves the link to open its new tab where it does not share', async () => {
    const { nav, handed, reads, fetcher } = device(true)
    const event = press()
    expect(await shared(event, PLAN, { nav, touch: false, fetcher })).toBe(true)
    expect({ stopped: event.defaultPrevented, handed, reads }).toEqual({ stopped: false, handed: [], reads: [] })
  })

  it('stops the link and shares the bytes it is given, fetching nothing and keeping nothing', async () => {
    const { nav, handed, reads, fetcher } = device(true)
    const event = press()
    expect(await shared(event, PLAN, { bytes: new Blob(['# The week\n']), nav, touch: true, fetcher })).toBe(true)
    const before = reads.length
    // Shared again with no bytes given, the file is read: nothing of the
    // bytes given was kept for it.
    await share(PLAN, nav, fetcher)
    expect({ stopped: event.defaultPrevented, handed, before, reads }).toEqual({
      stopped: true,
      handed: [
        ['plan.md', 'text/markdown', 11],
        ['plan.md', 'text/markdown', 10],
      ],
      before: 0,
      reads: ['/api/files/a1b2c3d4e5f60718'],
    })
  })

  it('reads the bytes of a picture it is given none of, and shares them', async () => {
    const { nav, handed, reads, fetcher } = device(true)
    expect(await shared(press(), HILL, { nav, touch: true, fetcher })).toBe(true)
    expect({ handed, reads }).toEqual({ handed: [['hill.jpg', 'image/jpeg', 10]], reads: ['/api/files/0718f6e5d4c3b2a1'] })
  })
})
