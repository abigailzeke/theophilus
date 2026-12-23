// The one function behind a press on a card or a file of the Files view,
// pressed(): by a plain press a picture opens in the viewer and Markdown or
// text in the reader, where its caller holds them, the link stopped; a
// press with a key held, or by another button, and a picture with no viewer
// given, are the link's own; and any other file goes where shared() sends
// it, the share sheet on a coarse pointer where the browser shares its
// type, a new tab elsewhere. readied() begins to read the bytes of a file
// a press would share, as the pointer comes down, and of no other.

import { afterEach, describe, expect, it, vi } from 'vitest'
import type { AttachedFile } from '../../src/lib/files'
import { pressed, readied } from '../../src/lib/open'
import { attached } from './attached'

const PLAN: AttachedFile = attached({ id: 'a1b2c3d4e5f60718', name: 'plan.md', media_type: 'text/markdown', bytes: 11, width: null, height: null, direction: 'presented' })
const NOTES: AttachedFile = attached({ ...PLAN, id: '1122334455667788', name: 'notes.txt', media_type: 'text/plain' })
const HILL: AttachedFile = attached({ ...PLAN, id: '0718f6e5d4c3b2a1', name: 'hill.png', media_type: 'image/png', width: 9, height: 11 })
const TICKETS: AttachedFile = attached({ ...PLAN, id: '99aa88bb77cc66dd', name: 'tickets.pdf', media_type: 'application/pdf' })

const sharing = { canShare: () => true, share: async () => {} } as unknown as Navigator
const press = (given: MouseEventInit = {}) => new MouseEvent('click', { cancelable: true, button: 0, ...given })

function openers() {
  const opened: string[] = []
  return { opened, to: { view: (file: AttachedFile) => void opened.push(`view ${file.name}`), read: (file: AttachedFile) => void opened.push(`read ${file.name}`) } }
}

afterEach(() => vi.unstubAllGlobals())

describe('a press on a file’s link', () => {
  it('opens a picture in the viewer and Markdown and text in the reader by a plain press, the link stopped', async () => {
    const { opened, to } = openers()
    const stopped: boolean[] = []
    for (const file of [HILL, PLAN, NOTES]) {
      const event = press()
      expect(await pressed(event, file, to, { nav: sharing, touch: true })).toBe(true)
      stopped.push(event.defaultPrevented)
    }
    expect({ opened, stopped }).toEqual({ opened: ['view hill.png', 'read plan.md', 'read notes.txt'], stopped: [true, true, true] })
  })

  it.each([
    ['with Meta held', { metaKey: true }],
    ['with Control held', { ctrlKey: true }],
    ['with Shift held', { shiftKey: true }],
    ['with Alt held', { altKey: true }],
    ['by the middle button', { button: 1 }],
  ])('leaves a press %s to the link, which opens a new tab', async (_how, given) => {
    const { opened, to } = openers()
    const events = [HILL, PLAN].map(() => press(given))
    await pressed(events[0], HILL, to, { touch: false })
    await pressed(events[1], PLAN, to, { touch: false })
    expect({ opened, stopped: events.map((event) => event.defaultPrevented) }).toEqual({ opened: [], stopped: [false, false] })
  })

  it('leaves a picture to its link where no viewer is given, as a card of the conversation has none', async () => {
    const event = press()
    await pressed(event, HILL, { read: () => {} }, { touch: false })
    expect(event.defaultPrevented).toBe(false)
  })

  it('sends a PDF to the share sheet on a coarse pointer that shares it, with its bytes read, and to a new tab elsewhere', async () => {
    const reads: string[] = []
    vi.stubGlobal('fetch', async (input: string) => {
      reads.push(input)
      return new Response('%PDF-1.4')
    })
    const handed: string[] = []
    const nav = { canShare: () => true, share: async ({ files }: { files: File[] }) => void handed.push(...files.map((file) => file.name)) } as unknown as Navigator
    const { opened, to } = openers()
    const shared = press()
    expect(await pressed(shared, TICKETS, to, { nav, touch: true })).toBe(true)
    const tab = press()
    expect(await pressed(tab, TICKETS, to, { nav, touch: false })).toBe(true)
    expect({ opened, handed, reads, stopped: [shared.defaultPrevented, tab.defaultPrevented] }).toEqual({
      opened: [],
      handed: ['tickets.pdf'],
      reads: ['/api/files/99aa88bb77cc66dd'],
      stopped: [true, false],
    })
  })

  it('begins to read, as the pointer comes down, the bytes of a file a press would share, and of no other', async () => {
    const reads: string[] = []
    vi.stubGlobal('fetch', async (input: string) => {
      reads.push(input)
      return new Response('bytes')
    })
    for (const file of [HILL, PLAN, attached({ ...TICKETS, id: 'ffeeddccbbaa0099' })]) readied(file, sharing, true)
    readied(attached({ ...TICKETS, id: '0099aabbccddeeff' }), sharing, false)
    expect(reads).toEqual(['/api/files/ffeeddccbbaa0099'])
  })
})
