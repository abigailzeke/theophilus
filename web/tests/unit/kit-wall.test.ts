// The kit's Wall: things drawn by its caller's slot in the order they are
// read in, what it says of one that is carried, and what it gives a page's
// own controls. Nothing is laid out here: how it looks and where things land
// is held by e2e/kit/wall.mjs, on the kit's page.

import { h, nextTick, reactive, ref } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { type Thing, Wall } from '../../src/components/ui/wall'
import { mount } from './kit-mount'

const thing = (id: string, across = 1): Thing => ({ id, across, down: 2 })
const shown = reactive<{ things: Thing[]; rest: number | null; byMouse: boolean }>({ things: [], rest: null, byMouse: false })
const wall = ref<InstanceType<typeof Wall> | null>(null)
let said: string[]
let takes: boolean
// What a page does as a thing is drawn anew.
let drawnAnew: () => void
let root: HTMLElement
let unmount: () => void

beforeEach(async () => {
  Object.assign(Element.prototype, { animate: vi.fn(), getAnimations: () => [], setPointerCapture: vi.fn(), releasePointerCapture: vi.fn(), hasPointerCapture: () => true })
  said = []
  takes = true
  drawnAnew = () => {}
  Object.assign(shown, { things: [thing('a'), thing('wide', 2), thing('b'), thing('c')], rest: 250, byMouse: false })
  const made = await mount(() => h(Wall, {
    ref: wall,
    things: shown.things,
    rest: shown.rest,
    byMouse: shown.byMouse,
    'data-testid': 'its-own',
    // Read by the caller as it draws, as a page's own controls read it: the
    // wall is then drawn again before the page is seen.
    'aria-description': wall.value?.drawn.join(),
    class: 'mt-3',
    onLift: (id) => said.push(`lift ${id}`),
    onCarry: (order) => said.push(`carry ${order}`),
    onDrop: (order) => {
      said.push(`drop ${order}`)
      if (takes) shown.things = order.map((id) => shown.things.find((each) => each.id === id)!)
    },
    onPutBack: () => said.push('put back'),
  }, { default: ({ id, held }: { id: string; held: boolean }) => h('button', { onVnodeUpdated: () => drawnAnew() }, `${id}${held ? ', held' : ''}`) }))
  root = made.root
  unmount = made.unmount
  vi.useFakeTimers()
})
afterEach(() => {
  unmount()
  vi.useRealTimers()
})

const words = () => [...root.querySelectorAll('[data-slot=wall-item]')].map((item) => item.textContent)
const on = (name: string, type: string, more: PointerEventInit = {}) => [...root.querySelectorAll('button')].find((button) => button.textContent!.startsWith(name))!.dispatchEvent(new PointerEvent(type, { bubbles: true, pointerId: 1, isPrimary: true, pointerType: 'touch', button: 0, buttons: 1, ...more }))
const lift = async (name: string) => {
  on(name, 'pointerdown')
  await vi.advanceTimersByTimeAsync(251)
}

describe('the wall', () => {
  it('is a list of what its caller draws, in the order it is read in, with the caller\'s own handle and class', () => {
    const list = root.firstElementChild!
    expect(words()).toEqual(['a', 'b', 'wide', 'c'])
    expect([list.tagName, list.getAttribute('role'), list.getAttribute('data-slot'), list.getAttribute('data-testid'), list.classList.contains('mt-3')]).toEqual(['UL', 'list', 'wall', 'its-own', true])
  })

  it('gives which one is in the hand, the order the things are drawn in, and those of single presses', async () => {
    const { drawn, held, stepped, first } = wall.value!
    await lift('b')
    expect({ held, drawn, later: stepped('a', 1), none: stepped('a', -1), first: first('c'), then: wall.value!.held }).toEqual({ held: null, drawn: ['a', 'b', 'wide', 'c'], later: ['wide', 'a', 'b', 'c'], none: null, first: ['c', 'a', 'wide', 'b'], then: 'b' })
  })

  it('leaves the focus with what has it, as its thing goes a step earlier or later, and gives it to nothing that had none', async () => {
    const step = async (by: -1 | 1) => {
      const order = wall.value!.stepped('b', by)!
      shown.things = order.map((id) => shown.things.find((each) => each.id === id)!)
      await nextTick()
      return [words().indexOf('b'), document.activeElement === document.body ? null : document.activeElement!.textContent]
    }
    const free = await step(-1)
    ;[...root.querySelectorAll('button')].find((button) => button.textContent === 'b')!.focus()
    expect([free, await step(1), await step(1), await step(-1), await step(-1)]).toEqual([[0, null], [1, 'b'], [3, 'b'], [1, 'b'], [0, 'b']])
    // Where the page gives it to another meanwhile, it stays with that one.
    drawnAnew = () => [...root.querySelectorAll('button')].find((button) => button.textContent === 'c')!.focus()
    expect(await step(1)).toEqual([1, 'c'])
  })

  it('gives the focus back to what had it in a thing that its caller makes inert in the hand, once it is let go, however', async () => {
    const button = [...root.querySelectorAll('button')].find((each) => each.textContent === 'b')!
    const has = () => (document.activeElement === document.body ? null : document.activeElement!.textContent)
    const seen: (string | null)[] = []
    for (const go of [() => on('b', 'pointerup'), () => window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))]) {
      button.focus()
      await lift('b')
      // As a browser takes it from what is inert, once that is drawn.
      button.blur()
      seen.push(has())
      go()
      await nextTick()
      seen.push(has())
      on('b', 'pointerup')
    }
    // It is given once, and not again to one that has lost it since.
    button.blur()
    shown.things = [...shown.things, thing('new')]
    await nextTick()
    expect([...seen, has()]).toEqual([null, 'b', null, 'b', null])
  })

  it('leaves the focus where the user has moved it to while a thing that had it was held, beside the wall or on it, once that is let go, however', async () => {
    const button = (name: string) => [...root.querySelectorAll('button')].find((each) => each.textContent!.startsWith(name))!
    const beside = document.body.appendChild(document.createElement('input'))
    const kept: boolean[] = []
    for (const to of [beside, button('c')]) for (const go of [() => on('b', 'pointerup'), () => window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))]) {
      button('b').focus()
      await lift('b')
      button('b').blur()
      to.focus()
      go()
      await nextTick()
      kept.push(document.activeElement === to)
      on('b', 'pointerup')
    }
    beside.remove()
    expect(kept).toEqual([true, true, true, true])
  })
})

describe('how many columns a thing stands across', () => {
  it('is said to its caller: as many as it asks for, more where it is grown over a hole, and one of each on a wall of one', async () => {
    vi.useRealTimers()
    vi.spyOn(window, 'getComputedStyle').mockReturnValue({ gridAutoRows: '', rowGap: '12px', columnGap: '12px', fontSize: '16px' } as CSSStyleDeclaration)
    const width = vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get')
    const seen: string[][] = []
    // Of two columns nothing fits beside b, which grows over the place there.
    for (const wide of [358, 240]) {
      width.mockReturnValue(wide)
      const made = await mount(() => h(Wall, { things: [thing('a', 2), thing('b'), thing('c', 2)] }, { default: ({ id, across }: { id: string; across: number }) => `${id}, ${across}` }))
      await nextTick()
      seen.push([...made.root.querySelectorAll('[data-slot=wall-item]')].map((item) => item.textContent!))
      made.unmount()
    }
    vi.restoreAllMocks()
    expect(seen).toEqual([['a, 2', 'b, 2', 'c, 2'], ['a, 1', 'b, 1', 'c, 1']])
  })
})

// By a finger that rests or trembles, or by a mouse that has only just pulled it.
describe('a thing that is held still', () => {
  beforeEach(() => {
    // Two columns, on rows of 60 with 12 between them.
    vi.spyOn(window, 'getComputedStyle').mockReturnValue({ gridAutoRows: '60px', rowGap: '12px', columnGap: '12px', fontSize: '16px', overflowY: 'visible' } as CSSStyleDeclaration)
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(358)
    vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function (this: Element) {
      return this.matches('[data-slot=wall]') ? new DOMRect(0, 0, 358, 2000) : new DOMRect()
    })
  })
  afterEach(() => vi.restoreAllMocks())
  const order = (...ids: string[]) => void (shown.things = ids.map((id) => shown.things.find((each) => each.id === id)!))

  it.each([
    ['a finger', () => lift('b'), 'touch'],
    ['a mouse', async () => {
      shown.byMouse = true
      await nextTick()
      on('b', 'pointerdown', { pointerType: 'mouse' })
      on('b', 'pointermove', { pointerType: 'mouse', clientX: 5 })
    }, 'mouse'],
  ])('is carried nowhere by %s though the wall is given other orders meanwhile: it stands where each has it, no order is said as it goes, and it is dropped in the very one that was given', async (_by, take, pointerType) => {
    await take()
    const seen = []
    for (const [at, ids] of [['c', 'b', 'a', 'wide'], ['b', 'c', 'a', 'wide'], ['wide', 'a', 'c', 'b']].entries()) {
      order(...ids)
      await vi.advanceTimersByTimeAsync(60)
      on('b', 'pointermove', { pointerType, clientX: 3, clientY: at * 3 })
      await vi.advanceTimersByTimeAsync(60)
      seen.push(words())
    }
    on('b', 'pointerup', { pointerType })
    await nextTick()
    expect(seen).toEqual([['c', 'b, held', 'a', 'wide'], ['b, held', 'c', 'a', 'wide'], ['wide', 'a', 'c', 'b, held']])
    expect([said, words()]).toEqual([['lift b', 'drop wide,a,c,b'], ['wide', 'a', 'c', 'b']])
  })

  it('is carried from where the finger has it once that has gone, whatever order the wall was given before, and home again as it comes back', async () => {
    await lift('b')
    order('b', 'c', 'a', 'wide')
    await vi.advanceTimersByTimeAsync(60)
    on('b', 'pointermove', { clientX: 0, clientY: 300 })
    await vi.advanceTimersByTimeAsync(60)
    const gone = words()
    on('b', 'pointermove', { clientX: 0, clientY: 0 })
    await vi.advanceTimersByTimeAsync(60)
    on('b', 'pointerup')
    expect([gone.indexOf('b, held') > 0, said[1]!.startsWith('carry '), said.at(-1)]).toEqual([true, true, expect.stringMatching(/^drop /)])
  })
})

describe('a thing that is carried', () => {
  it('is marked as held, with the place it would take, and is neither once it is dropped', async () => {
    const seen = () => [words(), [...root.querySelectorAll('[data-slot=wall-place]')].map((place) => [place.parentElement!.textContent, place.getAttribute('aria-hidden')])]
    await lift('b')
    const held = seen()
    on('b', 'pointerup')
    await nextTick()
    expect([held, seen()]).toEqual([[['a', 'b, held', 'wide', 'c'], [['b, held', 'true']]], [['a', 'b', 'wide', 'c'], []]])
    expect(said).toEqual(['lift b', 'drop a,wide,b,c'])
  })

  it('is drawn where its caller has it once it is let go: taken, or put back', async () => {
    // Nothing is laid out, so the wall is told of an order by its own hand.
    takes = false
    await lift('b')
    shown.things = [...shown.things, thing('new')]
    await nextTick()
    on('b', 'pointerup')
    await nextTick()
    expect([said.at(-1), words()]).toEqual(['drop a,wide,b,c,new', ['a', 'b', 'wide', 'c', 'new']])
  })

  it.each([
    ['in a new array', () => void (shown.things = shown.things.filter(({ id }) => id !== 'b'))],
    ['out of the same one', () => void shown.things.splice(2, 1)],
  ])('is put back, and said to be, as soon as it goes from the wall while it is in the hand, %s', async (_how, go) => {
    await lift('b')
    go()
    await nextTick()
    const at = [wall.value!.held, ...said]
    await vi.advanceTimersByTimeAsync(100)
    on('a', 'pointerup')
    expect([at, said, words()]).toEqual([[null, 'lift b', 'put back'], ['lift b', 'put back'], ['a', 'c', 'wide']])
  })

  it('is put back by its caller, where it was, said once and dropped nowhere as the finger lets go after; and with nothing in the hand, nothing is', async () => {
    const back = () => {
      wall.value!.putBack()
      return nextTick()
    }
    await back()
    const none = [...said]
    await lift('b')
    // Another comes while it is held, so that the wall draws anew.
    shown.things = [thing('new'), ...shown.things]
    await nextTick()
    await back()
    const put = [wall.value!.held, words(), root.querySelectorAll('[data-slot=wall-place]').length]
    on('b', 'pointerup')
    await back()
    const after = [...said]
    // And it can be lifted again.
    await vi.advanceTimersByTimeAsync(100)
    await lift('b')
    expect([none, put, after, wall.value!.held]).toEqual([[], [null, ['new', 'a', 'wide', 'b', 'c'], 0], ['lift b', 'put back'], 'b'])
  })

  it('is lifted by no finger where the caller asks no rest, and by a mouse where it says so; and only a wall that lifts keeps its words from being selected', async () => {
    const selects = () => root.querySelector('[data-slot=wall-part]')!.classList.contains('select-none')
    const byFinger = selects()
    shown.rest = null
    await nextTick()
    await lift('b')
    const none = [selects(), ...said]
    on('b', 'pointerup')
    shown.byMouse = true
    await nextTick()
    on('b', 'pointerdown', { pointerType: 'mouse' })
    on('b', 'pointermove', { pointerType: 'mouse', clientX: 20 })
    expect({ byFinger, none, byMouse: [selects(), ...said] }).toEqual({ byFinger: true, none: [false], byMouse: [true, 'lift b'] })
  })
})
