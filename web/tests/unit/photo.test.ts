// The agent's photo in the App: the crop to the arch's
// proportions, the two calls that set and remove it, the version the store
// holds and reads again, the arch that shows it over the initial, which
// stands whenever the photo cannot be shown, and the controls that choose,
// change and remove it, which send what was prepared and never the file
// chosen. The canvas itself is the end-to-end test's, in a real browser.

import { createApp, defineComponent, h, nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { LONGEST, PHOTO_WAIT, cropOf, photoPath, removePhoto, sendPhoto } from '../../src/lib/photo'
import { plain } from '../../src/lib/grants'
import { PARTS, sentenceOf, type LogEntry, type LogValue } from '../../src/lib/log'
import { W } from '../../src/lib/words'
import { pastTheMountingMillisecond } from './kit-mount'
import { named } from './named'

// The store the controls tell of a change, and what the server answers:
// the fake API's store, with the photo's two calls held here.
const held = vi.hoisted(() => ({
  fake: null as null | ReturnType<(typeof import('./fake'))['fake']>,
  prepared: [] as Blob[],
  prepare: null as null | ((file: Blob) => Promise<Blob>),
  sent: [] as Array<{ method: string; body: unknown; type: string | null }>,
  answer: null as null | (() => Response | Promise<Response>),
}))
vi.mock('../../src/app', async () => {
  const { fake } = await import('./fake')
  held.fake = fake()
  return { store: held.fake.store, api: held.fake.api }
})
vi.mock('../../src/lib/photo', async (original) => {
  const real = await original<typeof import('../../src/lib/photo')>()
  return { ...real, preparePhoto: (file: Blob) => held.prepare!(file) }
})

const flush = async () => {
  for (let round = 0; round < 6; round += 1) {
    await new Promise((resolve) => setTimeout(resolve, 0))
    await nextTick()
  }
}

// The fake's own readings of the names and of the waiting requests, put
// back after each test that changes them.
let names: null | ReturnType<typeof theFakeNow>['api']['names'] = null
let permissions: null | ReturnType<typeof theFakeNow>['api']['permissions'] = null
function theFakeNow() {
  return held.fake!
}
async function theFake() {
  await import('../../src/app')
  names ??= held.fake!.api.names
  permissions ??= held.fake!.api.permissions
  return held.fake!
}

function mounted(component: Parameters<typeof createApp>[0], props: Record<string, unknown> = {}) {
  const root = document.createElement('div')
  document.body.append(root)
  const app = createApp(component, props)
  app.mount(root)
  return { root, app }
}

afterEach(() => {
  document.body.innerHTML = ''
  if (held.fake && names) held.fake.api.names = names
  if (held.fake && permissions) held.fake.api.permissions = permissions
  if (held.fake) held.fake.world.photo = null
  vi.unstubAllGlobals()
  held.sent = []
  held.prepared = []
})

const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })

describe('the crop', () => {
  it('takes the largest square about the centre, which the round frame shows whole', () => {
    // A landscape photo of 4,032 by 3,024: its middle 3,024 by 3,024, drawn
    // at 768 by 768.
    expect(cropOf(4032, 3024)).toEqual({ sx: 504, sy: 0, sw: 3024, sh: 3024, width: 768, height: 768 })
    // A portrait one of 3,024 by 4,032: the same square, from 504 down.
    expect(cropOf(3024, 4032)).toEqual({ sx: 0, sy: 504, sw: 3024, sh: 3024, width: 768, height: 768 })
  })

  it('keeps a square and never draws more than LONGEST on a side', () => {
    for (const [width, height] of [
      [9, 11],
      [900, 1100],
      [1, 5000],
      [5000, 1],
      [768, 768],
      [7000, 9000],
    ]) {
      const crop = cropOf(width, height)
      expect(Math.max(crop.width, crop.height)).toBeLessThanOrEqual(LONGEST)
      expect([crop.sw, crop.width]).toEqual([crop.sh, crop.height])
      expect(crop.sx + crop.sw).toBeLessThanOrEqual(width)
      expect(crop.sy + crop.sh).toBeLessThanOrEqual(height)
      expect(Math.abs(crop.sx - (width - crop.sx - crop.sw))).toBeLessThanOrEqual(1)
      expect(Math.abs(crop.sy - (height - crop.sy - crop.sh))).toBeLessThanOrEqual(1)
    }
  })

  it('never makes a small picture larger', () => {
    expect(cropOf(90, 110)).toEqual({ sx: 0, sy: 10, sw: 90, sh: 90, width: 90, height: 90 })
  })
})

describe('the two calls', () => {
  function fetcher(answer: () => Response | Promise<Response>) {
    return async (input: RequestInfo | URL, init?: RequestInit) => {
      held.sent.push({ method: init?.method ?? 'GET', body: init?.body, type: new Headers(init?.headers).get('Content-Type') })
      expect(String(input)).toBe('/api/agent-photo')
      return answer()
    }
  }

  it('sends the prepared picture as the body, and gives the version kept', async () => {
    const prepared = new Blob([new Uint8Array([0xff, 0xd8, 0xff])], { type: 'image/jpeg' })
    const result = await sendPhoto(fetcher(() => json(200, { photo: 'a'.repeat(32) })), prepared)
    expect(result).toEqual({ ok: true, data: { photo: 'a'.repeat(32) } })
    expect(held.sent).toEqual([{ method: 'PUT', body: prepared, type: 'image/jpeg' }])
  })

  it('gives the server’s refusal, and "unreachable" when it did not answer', async () => {
    const prepared = new Blob(['x'])
    expect(await sendPhoto(fetcher(() => json(415, { error: 'not_a_photo', message: 'A photo is a JPEG, a PNG or a WebP.' })), prepared)).toEqual({
      ok: false,
      kind: 'refused',
      status: 415,
      error: 'not_a_photo',
      message: 'A photo is a JPEG, a PNG or a WebP.',
    })
    expect(
      await sendPhoto(async () => {
        throw new TypeError('Failed to fetch')
      }, prepared),
    ).toEqual({ ok: false, kind: 'unreachable' })
    expect(await sendPhoto(fetcher(() => new Response('<html>', { status: 502 })), prepared)).toMatchObject({ ok: false, error: 'unreadable', status: 502 })
    expect(await sendPhoto(fetcher(() => json(200, { photo: 7 })), prepared)).toMatchObject({ ok: false, error: 'unreadable' })
  })

  it('is "unreachable" once no answer has come within PHOTO_WAIT, set or removed, so that it always ends', async () => {
    const waits: number[] = []
    const timeout = vi.spyOn(AbortSignal, 'timeout').mockImplementation((milliseconds) => {
      waits.push(milliseconds)
      return AbortSignal.abort()
    })
    // A server that never answers: the browser gives up at the signal alone.
    const silent = ((_input: RequestInfo | URL, init?: RequestInit) =>
      new Promise<Response>((_, reject) => {
        const { signal } = init!
        if (signal!.aborted) reject(signal!.reason)
        else signal!.addEventListener('abort', () => reject(signal!.reason))
      })) as typeof fetch
    const given = [await sendPhoto(silent, new Blob(['x'])), await removePhoto(silent)]
    timeout.mockRestore()
    expect(given).toEqual([{ ok: false, kind: 'unreachable' }, { ok: false, kind: 'unreachable' }])
    expect(waits).toEqual([PHOTO_WAIT, PHOTO_WAIT])
  })

  it('removes the photo, and says whether there was one', async () => {
    expect(await removePhoto(fetcher(() => json(200, { photo: null, removed: true })))).toEqual({ ok: true, data: { photo: null, removed: true } })
    expect(held.sent).toEqual([{ method: 'DELETE', body: undefined, type: null }])
  })

  it('asks for a photo by its version', () => {
    expect(photoPath('0123456789abcdef0123456789abcdef')).toBe('/api/agent-photo?v=0123456789abcdef0123456789abcdef')
    expect(photoPath('a&b')).toBe('/api/agent-photo?v=a%26b')
  })
})

describe('the version the store holds', () => {
  // The reading of the waiting requests, as the App makes it every three
  // seconds while in view, with the photo's version beside them.
  const waiting = (photo: string | null) => async () => ({ ok: true as const, data: { permissions: [], photo } })

  it('is set by a change of this device’s, and read again with the waiting requests', async () => {
    const { store, api } = await theFake()
    await store.start()
    expect(store.state.names?.photo ?? null).toBeNull()
    store.photoChanged('1'.repeat(32))
    expect(store.state.names?.photo).toBe('1'.repeat(32))
    // Another device changes it: the next reading of the waiting requests,
    // a device kept in view, shows the server's, and so does a refresh.
    api.permissions = waiting('2'.repeat(32))
    await store.readPermissions()
    expect(store.state.names?.photo).toBe('2'.repeat(32))
    api.permissions = waiting(null)
    await store.refresh()
    expect(store.state.names?.photo).toBeNull()
  })

  it('adds no request: the names are not read again, by a reading or a refresh', async () => {
    const { store, api } = await theFake()
    await store.start()
    let read = 0
    api.names = async () => {
      read += 1
      return { ok: true, data: named({ agent: 'Agent', user: 'User', photo: '4'.repeat(32) }) }
    }
    api.permissions = waiting('5'.repeat(32))
    await store.readPermissions()
    await store.refresh()
    expect(read).toBe(0)
    expect(store.state.names?.photo).toBe('5'.repeat(32))
  })

  it('is never put back to an older one by a reading begun before a change', async () => {
    const { store, api } = await theFake()
    await store.start()
    let release: () => void = () => {}
    api.permissions = () =>
      new Promise((resolve) => {
        release = () => resolve({ ok: true, data: { permissions: [], photo: 'old'.padEnd(32, '0') } })
      })
    const reading = store.readPermissions()
    store.photoChanged('new'.padEnd(32, '0'))
    release()
    await reading
    expect(store.state.names?.photo).toBe('new'.padEnd(32, '0'))
  })

})

describe('the arch', () => {
  it('shows the photo of the version given over the initial, for the eye alone', async () => {
    const { default: AgentPortrait } = await import('../../src/components/AgentPortrait.vue')
    const { root, app } = mounted(AgentPortrait, { name: 'Rowan', size: 'opening', photo: 'f'.repeat(32) })
    const img = root.querySelector('img[data-testid=portrait-photo]')
    expect(img?.getAttribute('src')).toBe(`/api/agent-photo?v=${'f'.repeat(32)}`)
    expect(img?.getAttribute('alt')).toBe('')
    expect(root.querySelector('[data-testid=portrait-initial]')?.textContent).toBe('R')
    expect(root.querySelector('[data-testid=agent-portrait]')?.getAttribute('aria-hidden')).toBe('true')
    app.unmount()
  })

  it('leaves the initial standing when the photo fails to load, and tries a new version', async () => {
    const { default: AgentPortrait } = await import('../../src/components/AgentPortrait.vue')
    const fake = await theFake()
    await fake.store.start()
    fake.store.photoChanged('a'.repeat(32))
    const { root, app } = mounted(AgentPortrait, { name: 'Rowan', size: 'top' })
    const img = root.querySelector('img[data-testid=portrait-photo]')!
    expect(img.getAttribute('src')).toBe(`/api/agent-photo?v=${'a'.repeat(32)}`)
    img.dispatchEvent(new Event('error'))
    await nextTick()
    expect(root.querySelector('img[data-testid=portrait-photo]')).toBeNull()
    expect(root.querySelector('[data-testid=portrait-initial]')?.textContent).toBe('R')
    fake.store.photoChanged('b'.repeat(32))
    await nextTick()
    expect(root.querySelector('img[data-testid=portrait-photo]')?.getAttribute('src')).toBe(`/api/agent-photo?v=${'b'.repeat(32)}`)
    fake.store.photoChanged(null)
    await nextTick()
    expect(root.querySelector('img[data-testid=portrait-photo]')).toBeNull()
    app.unmount()
  })

  it('has a failure that comes late noted for the version that failed: a photo set since then is shown, and one that failed is not asked for again', async () => {
    const { default: AgentPortrait } = await import('../../src/components/AgentPortrait.vue')
    const fake = await theFake()
    await fake.store.start()
    const [older, newer] = ['a', 'b'].map((each) => each.repeat(32))
    const { root, app } = mounted(AgentPortrait, { name: 'Rowan', size: 'top' })
    const photo = () => root.querySelector('img[data-testid=portrait-photo]')
    const give = async (version: string | null) => {
      fake.store.state.names!.photo = version
      await nextTick()
      return photo()
    }
    // Its failure comes once another is set.
    const first = await give(older)
    await give(newer)
    first?.dispatchEvent(new Event('error'))
    await nextTick()
    expect(photo()?.getAttribute('src')).toBe(`/api/agent-photo?v=${newer}`)
    // Its failure comes once there is none, and the names then bring it back.
    const second = photo()
    await give(null)
    second?.dispatchEvent(new Event('error'))
    expect(await give(newer)).toBeNull()
    app.unmount()
  })

  it('tries a photo that failed to load once more at the App’s next refresh, and only then', async () => {
    const { default: AgentPortrait } = await import('../../src/components/AgentPortrait.vue')
    const fake = await theFake()
    await fake.store.start()
    fake.world.photo = 'c'.repeat(32)
    fake.store.photoChanged('c'.repeat(32))
    const { root, app } = mounted(AgentPortrait, { name: 'Rowan', size: 'top' })
    const first = root.querySelector('img[data-testid=portrait-photo]')!
    first.dispatchEvent(new Event('error'))
    await nextTick()
    expect(root.querySelector('img[data-testid=portrait-photo]')).toBeNull()
    // A reading of the waiting requests that brings the same version is no
    // refresh: the initial stands.
    await fake.store.readPermissions()
    await nextTick()
    expect(root.querySelector('img[data-testid=portrait-photo]')).toBeNull()
    // The next refresh tries it once more, in an img of its own.
    await fake.store.refresh()
    await nextTick()
    const again = root.querySelector('img[data-testid=portrait-photo]')
    expect(again).not.toBeNull()
    expect(again).not.toBe(first)
    expect(again?.getAttribute('src')).toBe(`/api/agent-photo?v=${'c'.repeat(32)}`)
    // Failed again, the initial stands until the refresh after.
    again!.dispatchEvent(new Event('error'))
    await nextTick()
    expect(root.querySelector('img[data-testid=portrait-photo]')).toBeNull()
    expect(root.querySelector('[data-testid=portrait-initial]')?.textContent).toBe('R')
    await fake.store.refresh()
    await nextTick()
    expect(root.querySelector('img[data-testid=portrait-photo]')).not.toBeNull()
    app.unmount()
  })

  it('shows no photo when none is given', async () => {
    const { default: AgentPortrait } = await import('../../src/components/AgentPortrait.vue')
    const { root, app } = mounted(AgentPortrait, { name: 'Rowan', size: 'settings', photo: null })
    expect(root.querySelector('img')).toBeNull()
    expect(root.querySelector('[data-testid=portrait-initial]')?.textContent).toBe('R')
    app.unmount()
  })
})

describe('the controls', () => {
  // The controls as the first start and the agent's dialog hold them:
  // given the version the store holds, as it changes, and by the first
  // start a line for while there is none.
  async function control(props: { photo?: string; hint?: string; busy?: boolean[] }) {
    const fake = await theFake()
    await fake.store.start()
    fake.store.photoChanged(props.photo ?? null)
    const { default: PhotoControl } = await import('../../src/components/PhotoControl.vue')
    const holder = defineComponent({
      setup: () => () => h(PhotoControl, { photo: fake.store.state.names?.photo ?? null, onBusy: (isBusy: boolean) => props.busy?.push(isBusy) }, props.hint ? { default: () => h('p', { 'data-testid': 'hint' }, props.hint) } : undefined),
    })
    const shown = mounted(holder)
    await pastTheMountingMillisecond()
    return { ...shown, fake }
  }

  function choose(root: Element, file: File) {
    const field = root.querySelector('input[type=file]') as HTMLInputElement
    Object.defineProperty(field, 'files', { value: [file], configurable: true })
    field.dispatchEvent(new Event('change'))
  }

  const words = (root: Element) => [...root.querySelectorAll('button')].map((button) => button.textContent?.trim())

  it('offers a photo word for word, with what its caller says of having none', async () => {
    const { root, app } = await control({ hint: 'Optional.' })
    expect(words(root)).toEqual(['Add photo'])
    expect(root.querySelector('[data-testid=hint]')?.textContent).toBe('Optional.')
    app.unmount()
    const plain = await control({})
    expect(plain.root.querySelector('[data-testid=hint]')).toBeNull()
    plain.app.unmount()
  })

  it('changes or removes one once there is one, word for word, with nothing said of having none', async () => {
    const { root, app } = await control({ photo: 'c'.repeat(32), hint: 'Optional.' })
    expect(words(root)).toEqual(['Change photo', 'Remove photo'])
    expect(root.querySelector('[data-testid=hint]')).toBeNull()
    app.unmount()
  })

  it('is a button for each control, reached by the keyboard, and the file’s own field is out of the way', async () => {
    const { root, app } = await control({ photo: 'c'.repeat(32) })
    for (const button of root.querySelectorAll('button')) {
      expect(button.getAttribute('type')).toBe('button')
      expect(button.tabIndex).toBe(0)
      expect(button.textContent?.trim()).not.toBe('')
    }
    const field = root.querySelector('input[type=file]') as HTMLInputElement
    // Kept from the eye too, which e2e/photo.mjs measures where it is drawn.
    expect([field.tabIndex, field.getAttribute('aria-hidden'), field.accept]).toEqual([-1, 'true', 'image/*'])
    app.unmount()
  })

  it('opens the file’s field when Choose a photo is pressed', async () => {
    const { root, app } = await control({})
    const field = root.querySelector('input[type=file]') as HTMLInputElement
    const opened = vi.fn()
    field.addEventListener('click', opened)
    ;(root.querySelector('[data-testid=photo-choose]') as HTMLButtonElement).click()
    expect(opened).toHaveBeenCalledTimes(1)
    app.unmount()
  })

  it('sends what was prepared, never the file chosen, and the store then holds the version kept', async () => {
    const chosen = new File([new Uint8Array([0xff, 0xd8, 0xff, 0xe1, 0x45, 0x78, 0x69, 0x66])], 'IMG_0001.jpg', { type: 'image/jpeg' })
    const prepared = new Blob([new Uint8Array([0xff, 0xd8, 0xff, 0xdb])], { type: 'image/jpeg' })
    held.prepare = async (file) => {
      held.prepared.push(file)
      return prepared
    }
    const bodies: unknown[] = []
    vi.stubGlobal('fetch', async (_input: RequestInfo | URL, init?: RequestInit) => {
      bodies.push(init?.body)
      return json(200, { photo: 'd'.repeat(32) })
    })
    const { root, app, fake } = await control({})
    choose(root, chosen)
    await flush()
    expect(held.prepared).toEqual([chosen])
    expect(bodies).toEqual([prepared])
    expect(bodies).not.toContain(chosen)
    expect(fake.store.state.names?.photo).toBe('d'.repeat(32))
    expect(root.querySelector('[role=status]')?.textContent).toBe('Photo updated.')
    app.unmount()
  })

  it('says that it is busy from a picture chosen, or a removal, until its outcome is said, whichever it is', async () => {
    held.prepare = async () => new Blob(['x'], { type: 'image/jpeg' })
    const answers: Array<(response: Response) => void> = []
    vi.stubGlobal('fetch', () => new Promise<Response>((resolve) => answers.push(resolve)))
    const busy: boolean[] = []
    const { root, app } = await control({ photo: 'e'.repeat(32), busy })
    const said = () => [[...busy], root.querySelector('[role=alert]')?.textContent ?? null, root.querySelector('[role=status]')?.textContent]
    const steps = [said()]
    choose(root, new File(['x'], 'photo.jpg'))
    await flush()
    steps.push(said())
    answers.shift()!(json(500, { error: 'failed', message: '' }))
    await flush()
    steps.push(said())
    ;(root.querySelector('[data-testid=photo-remove]') as HTMLButtonElement).click()
    await flush()
    steps.push(said())
    answers.shift()!(json(200, { photo: null, removed: true }))
    await flush()
    steps.push(said())
    app.unmount()
    expect(steps).toEqual([
      [[false], null, ''],
      [[false, true], null, ''],
      [[false, true, false], W.photo.failed, ''],
      [[false, true, false, true], null, ''],
      [[false, true, false, true, false], null, W.photo.removed],
    ])
  })

  it('says a picture the browser cannot read, and sends nothing', async () => {
    held.prepare = async () => {
      const { PhotoUnreadable } = await import('../../src/lib/photo')
      throw new PhotoUnreadable()
    }
    const sent = vi.fn()
    vi.stubGlobal('fetch', sent)
    const { root, app, fake } = await control({})
    choose(root, new File(['%PDF-1.7'], 'notes.pdf', { type: 'application/pdf' }))
    await flush()
    expect(sent).not.toHaveBeenCalled()
    expect(root.querySelector('[role=alert]')?.textContent).toBe('Could not read this image. Choose another.')
    expect(fake.store.state.names?.photo ?? null).toBeNull()
    app.unmount()
  })

  it('says a refusal of the server’s, or its silence, and changes nothing', async () => {
    held.prepare = async () => new Blob(['x'], { type: 'image/jpeg' })
    for (const [answer, sentence] of [
      [() => json(415, { error: 'not_a_photo', message: '' }), W.photo.refused],
      [() => json(400, { error: 'too_many_pixels', message: '' }), W.photo.refused],
      [() => json(500, { error: 'failed', message: '' }), W.photo.failed],
      [
        () => {
          throw new TypeError('Failed to fetch')
        },
        W.photo.unreachable,
      ],
    ] as Array<[() => Response, string]>) {
      vi.stubGlobal('fetch', async () => answer())
      const { root, app, fake } = await control({ photo: 'e'.repeat(32) })
      choose(root, new File(['x'], 'photo.jpg'))
      await flush()
      expect(root.querySelector('[role=alert]')?.textContent).toBe(sentence)
      expect(fake.store.state.names?.photo).toBe('e'.repeat(32))
      app.unmount()
    }
  })

  it('removes the photo, and the focus goes to the control that chooses another', async () => {
    vi.stubGlobal('fetch', async (_input: RequestInfo | URL, init?: RequestInit) => {
      held.sent.push({ method: init?.method ?? 'GET', body: init?.body, type: null })
      return json(200, { photo: null, removed: true })
    })
    const { root, app, fake } = await control({ photo: 'f'.repeat(32) })
    const remove = root.querySelector('[data-testid=photo-remove]') as HTMLButtonElement
    remove.focus()
    remove.click()
    await flush()
    expect(held.sent.map((each) => each.method)).toEqual(['DELETE'])
    expect(fake.store.state.names?.photo).toBeNull()
    expect(root.querySelector('[role=status]')?.textContent).toBe('Photo removed.')
    expect(root.querySelector('[data-testid=photo-remove]')).toBeNull()
    expect(document.activeElement).toBe(root.querySelector('[data-testid=photo-choose]'))
    app.unmount()
  })

  it('says it is setting the photo while it does, and takes no second press meanwhile', async () => {
    const finishing: Array<(value: Blob) => void> = []
    held.prepare = () => new Promise((resolve) => finishing.push(resolve))
    const sent = vi.fn(async () => json(200, { photo: '9'.repeat(32) }))
    vi.stubGlobal('fetch', sent)
    const { root, app } = await control({})
    choose(root, new File(['x'], 'photo.jpg'))
    await flush()
    expect(root.querySelector('[data-testid=photo-choose]')?.textContent?.trim()).toBe('Uploading…')
    expect(root.querySelector('[data-testid=photo-choose]')?.getAttribute('aria-busy')).toBe('true')
    choose(root, new File(['y'], 'other.jpg'))
    await flush()
    expect(finishing).toHaveLength(1)
    for (const finish of finishing) finish(new Blob(['z'], { type: 'image/jpeg' }))
    await flush()
    expect(sent).toHaveBeenCalledTimes(1)
    app.unmount()
  })
})

describe('the log', () => {
  const entry = (name: string, fields: Record<string, LogValue>, outcome: string | null = 'ok'): LogEntry => ({
    id: 1,
    time: '2026-12-12T18:00:00.000+08:00',
    level: 'info',
    component: 'agent_photo',
    name,
    message_id: null,
    session: null,
    task: null,
    duration_ms: 3,
    outcome,
    repeated: 1,
    last_time: null,
    fields: Object.entries(fields),
  })
  const says = (name: string, fields: Record<string, LogValue>, outcome: string | null = 'ok') => plain(sentenceOf(entry(name, fields, outcome)))

  it('says a photo set, read or removed, with who did it, its size and its type', () => {
    expect(says('agent_photo.save', { caller: 'api_server', bytes: 41233, image_type: 'image/jpeg', width: 628, height: 768 })).toBe(
      'The API server saved the agent photo: JPEG, 628 × 768 pixels, 41,233 bytes.',
    )
    expect(says('agent_photo.read', { caller: 'api_server', present: true, bytes: 223, image_type: 'image/png', width: 9, height: 11 })).toBe(
      'The API server read the agent photo: PNG, 9 × 11 pixels, 223 bytes.',
    )
    expect(says('agent_photo.read', { caller: 'api_server', present: false })).toBe('The API server found no agent photo.')
    expect(says('agent_photo.remove', { caller: 'api_server', removed: true })).toBe('The API server removed the agent photo.')
    expect(says('agent_photo.remove', { caller: 'api_server', removed: false })).toBe('The API server found no agent photo to remove.')
  })

  it('says why a picture was refused, by the reason the entry gives', () => {
    expect(says('agent_photo.save', { caller: 'api_server', bytes: 205, reason: 'not_a_photo' }, 'PhotoRefused')).toBe(
      'Rejected an image of 205 bytes as the agent photo: not a JPEG, PNG or WebP.',
    )
    expect(says('agent_photo.save', { caller: 'api_server', reason: 'too_many_pixels' }, 'PhotoRefused')).toBe(
      'Rejected an image as the agent photo: more than 4,096 pixels on a side.',
    )
    expect(says('agent_photo.save', { caller: 'api_server' }, 'PermissionError')).toBe('Saving the agent photo failed: access was denied.')
  })

  it('names the part, and finds it among the settings', () => {
    expect(W.log.components.agent_photo).toBe('Agent photo')
    expect(PARTS.find((part) => part.key === 'settings')?.components).toContain('agent_photo')
  })
})

describe('the words', () => {
  it('are those of the first start', () => {
    expect(W.names.intro).toBe('Choose a name for your agent, and the name it should call you. Names can’t be changed later.')
    expect(W.photo.choose).toBe('Add photo')
    expect(W.photo.hint('Rowan')).toBe('Optional. Without one, Rowan’s initial is shown.')
    expect(W.photo.hint('')).toBe('Optional. Without one, the initial of your agent’s name is shown.')
  })
})
