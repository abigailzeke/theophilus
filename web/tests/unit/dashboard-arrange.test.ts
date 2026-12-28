// The dashboard's page while it is arranged, as jsdom sees it, over panels of
// tools nobody has heard of: the bar's controls (DashboardArrange.vue), what
// each asks for and when each is off; what is not shown (DashboardNotShown.vue),
// by where it comes from; what begins arranging and ends it (DashboardTop.vue),
// whose second press of a double one is none; and where the focus is after each. How they look, and where they stand, is
// held by e2e/kit/dashboard-page.mjs.

import { h, nextTick, reactive } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import DashboardTop from '../../src/components/DashboardTop.vue'
import { idsOf } from '../../src/lib/place'
import { away, board, focus, layOut, lost, stand, unheard } from './dashboard-stand'
import { mount } from './kit-mount'

type Stand = Awaited<ReturnType<typeof stand>>
let page: Stand | null = null
const given = async (...of: Parameters<typeof stand>) => (page = await stand(...of))
beforeEach(() => layOut())
afterEach(() => {
  page?.unmount()
  page = null
  vi.useRealTimers()
  vi.restoreAllMocks()
})

const heard = (element: Element | null) => element?.textContent?.replace(/[\u2068\u2069]/g, '').replace(/\s+/g, ' ').trim() ?? null
const drawn = ({ all }: Stand) => all('dashboard-tile').map((tile) => tile.dataset.panel)
const key = async (it: Stand, name: string) => {
  document.activeElement!.dispatchEvent(new KeyboardEvent('keydown', { key: name, bubbles: true, cancelable: true }))
  await it.settle()
}
// Which of the bar's controls are shown as off.
const off = ({ root }: Stand) => [...root.querySelectorAll<HTMLElement>('[data-testid=arrange-bar] button[aria-disabled=true]')].map((control) => control.dataset.testid!.replace('arrange-', ''))
const picked = ({ one }: Stand) => heard(one('arrange-bar')?.querySelector('bdi') ?? null)
const on = ({ root }: Stand) => [...root.querySelectorAll<HTMLElement>('[data-testid=arrange-bar] button[aria-pressed=true]')].map((control) => control.getAttribute('aria-label'))

describe('the bar', () => {
  it('says how a panel is picked, and then the title of the one that is, until that is pressed again', async () => {
    const it = await given({ panels: board('small', 'small'), arranging: true })
    const [first] = it.props.panels
    const hint = heard(it.one('arrange-hint'))
    await it.press(it.pick(first!.id))
    const said = [it.root.querySelector('[role=toolbar]')!.getAttribute('aria-label'), picked(it), it.all('arrange-hint').length]
    await it.press(it.pick(first!.id))
    expect([hint, said, it.all('arrange-bar').length, it.said]).toEqual(['Drag a panel to move it. Click it for more.Hold a panel to drag it. Tap it for more.', [first!.title, first!.title, 0], 0, []])
  })

  it('asks for the order of every panel with the one picked moved, and says which, those not shown where they were, and for the one first in one press', async () => {
    const [a, b, c, hidden] = [...board('small', 'small', 'small'), ...away(board('small'))]
    const it = await given({ panels: [a!, hidden!, b!, c!], arranging: true })
    await it.press(it.pick(c!.id))
    const seen = [off(it)]
    for (const move of ['arrange-earlier', 'arrange-later', 'arrange-first', 'arrange-first']) {
      await it.press(it.one(move)!)
      seen.push(off(it))
    }
    expect(it.said).toEqual([['arrange', [a!, hidden!, c!, b!]], ['arrange', [a!, hidden!, b!, c!]], ['arrange', [c!, a!, hidden!, b!]]].map(([word, order]) => [word, idsOf(order as { id: string }[]), c!.id]))
    expect([seen, heard(it.one('dashboard-said'))]).toEqual([[['later'], [], ['later'], ['first', 'earlier'], ['first', 'earlier']], `${c!.title}: 1 of 3`])
  })

  it('has later off for a tile that is not drawn last, where no order takes it further', async () => {
    // The third stands beside the first, before the wide one that has no room
    // there.
    const it = await given({ panels: board('small', 'wide', 'small'), arranging: true })
    const [a, wide, b] = idsOf(it.props.panels)
    await it.press(it.pick(b!))
    expect([drawn(it), off(it)]).toEqual([[a, b, wide], ['later']])
  })

  it('is told nothing of an order that was not taken, and leaves the tile where it is', async () => {
    const it = await given({ panels: board('small', 'small', 'small'), arranging: true }, false)
    const before = drawn(it)
    await it.press(it.pick(before[0]!))
    await it.press(it.one('arrange-later')!)
    expect([it.said.length, drawn(it), heard(it.one('dashboard-said')), off(it)]).toEqual([1, before, '', ['first', 'earlier']])
  })

  it('asks for the size pressed, shows the one there is as on, and says nothing for that one', async () => {
    const it = await given({ panels: board('small', 'small'), arranging: true })
    const { id } = it.props.panels[0]!
    await it.press(it.pick(id))
    const seen = [on(it)]
    for (const size of ['small', 'wide', 'tall']) {
      await it.press(it.one(`arrange-${size}`)!)
      seen.push(on(it))
    }
    expect([it.said, seen]).toEqual([[['size', id, 'wide'], ['size', id, 'tall']], [['Small'], ['Small'], ['Wide'], ['Tall']]])
  })

  it('brings a tile that a press picks, moves, sizes or shows into view, and none that is not given so', async () => {
    const [a, b, hidden] = [...board('small', 'small'), ...away(board('small'))]
    const brought = vi.mocked(Element.prototype.scrollIntoView)
    for (const takes of [true, false]) {
      brought.mockClear()
      const it = await given({ panels: [a!, b!, hidden!], arranging: true }, takes)
      const seen = []
      for (const press of [() => it.pick(a!.id), () => it.one('arrange-later')!, () => it.one('arrange-wide')!, () => it.one('not-shown')!.querySelector<HTMLElement>('[data-panel]')!]) {
        await it.press(press())
        seen.push(brought.mock.calls.length)
      }
      it.unmount()
      expect(seen).toEqual(takes ? [1, 2, 3, 4] : [1, 1, 1, 1])
    }
    page = null
  })

  // By then the user is at something else.
  it('moves nothing for a tile that is given so later, and says nothing of it', async () => {
    const [a, b, hidden] = [...board('small', 'small'), ...away(board('small'))]
    const it = await given({ panels: [a!, b!, hidden!], arranging: true }, false)
    await it.press(it.pick(a!.id))
    for (const [press, later] of [
      [() => it.one('arrange-later')!, [b!, a!, hidden!]],
      [() => it.one('arrange-wide')!, [b!, { ...a!, size: 'wide' }, hidden!]],
      [() => it.one('not-shown')!.querySelector<HTMLElement>('[data-panel]')!, [b!, { ...a!, size: 'wide' }, { ...hidden!, shown: true }]],
    ] as const) {
      await it.press(press())
      it.props.panels = later
      await it.settle()
    }
    expect([vi.mocked(Element.prototype.scrollIntoView).mock.calls.length, it.said.length, drawn(it).length, heard(it.one('dashboard-said'))]).toEqual([1, 3, 3, ''])
  })

  it('holds what hides a panel, and what shows one, while the last choice of it is being saved', async () => {
    const [a, hidden] = [...board('small'), ...away(board('small'))]
    const it = await given({ panels: [{ ...a!, saving: true }, { ...hidden!, saving: true }], arranging: true })
    await it.press(it.pick(a!.id))
    await it.press(it.one('arrange-hide')!)
    await it.press(it.one('not-shown')!.querySelector<HTMLElement>('[data-panel]')!)
    expect([it.said, off(it)]).toEqual([[], ['hide', 'first', 'earlier', 'later']])
  })

  it('has why the last change was not kept over it, whose Retry asks for it again', async () => {
    const [panel] = board('small')
    const it = await given({ panels: [panel], arranging: true, notKept: lost(panel) })
    await it.press(it.pick(panel.id))
    const refusal = it.one('dashboard-refused')!
    await it.press(refusal.querySelector('button')!)
    expect([heard(refusal.querySelector('[role=alert]')), Boolean(refusal.compareDocumentPosition(it.one('arrange-bar')!) & Node.DOCUMENT_POSITION_FOLLOWING), it.said]).toEqual(['Could not save the change.', true, [['again']]])
  })

  it('has why a size was not kept over it, in the words that a panel shown or hidden has, and still after Done, with its Retry', async () => {
    const [panel] = board('small')
    const seen = []
    for (const failure of ['xfailure', 'newer_version', 'settings_unreadable']) for (const of of ['size', 'panel'] as const) {
      const it = await given({ panels: [panel], arranging: true, notKept: lost(panel, { of, failure }) })
      const says = () => heard(it.one('dashboard-refused')!.querySelector('[role=alert]'))
      const arranged = says()
      it.props.arranging = false
      await nextTick()
      await it.press(it.one('dashboard-refused')!.querySelector('button')!)
      seen.push([arranged, says(), it.said])
      it.unmount()
    }
    page = null
    expect([seen[0], seen[2], seen[4]]).toEqual([seen[1], seen[3], seen[5]])
    expect(seen.map(([one, other]) => [one !== '', one === other])).toEqual(Array(6).fill([true, true]))
    expect(new Set(seen.map(([one]) => one)).size).toBe(3)
    expect(seen.every(([, , said]) => JSON.stringify(said) === '[["again"]]')).toBe(true)
  })
})

describe('what was not kept, asked for again', () => {
  const [a, b, c, hidden] = [...board('small', 'small', 'small'), ...away(board('small'))]
  const ORDER = [b!, c!, hidden!, a!]
  const SHOWN = [a!, b!, c!, { ...hidden!, shown: true }]
  const pressed = async (given: Parameters<typeof stand>[0], again?: Parameters<typeof stand>[2], by?: 'key') => {
    const it = page = await stand({ arranging: true, ...given }, true, again)
    if (given.arranging !== false) await it.press(it.pick(b!.id))
    vi.mocked(Element.prototype.scrollIntoView).mockClear()
    await it.press(it.one('dashboard-refused')!.querySelector('button')!, by)
    const brought = vi.mocked(Element.prototype.scrollIntoView).mock.contexts.map((element) => (element as HTMLElement).dataset.panel)
    return { it, now: [brought, picked(it), heard(it.one('dashboard-said'))] }
  }

  it('is followed as the press that first asked for it was: a tile that is moved is picked, brought clear whole and heard where it stands, and one that is shown is picked and brought clear', async () => {
    const panels = [a!, b!, c!, hidden!]
    const moved = await pressed({ panels, notKept: lost(a!, { of: 'order' }) }, () => ({ panels: ORDER, notKept: null }), 'key')
    const seen = [[...moved.now, focus()]]
    moved.it.unmount()
    const shown = await pressed({ panels, notKept: lost(hidden!) }, () => ({ panels: SHOWN, notKept: null }), 'key')
    seen.push([...shown.now, focus()])
    expect(seen).toEqual([[[a!.id], a!.title, `${a!.title}: 3 of 3`, `arrange-first of ${a!.id}`], [[hidden!.id], hidden!.title, '', `arrange-first of ${hidden!.id}`]])
  })

  it('is followed of a size as well: its tile, which is there, is brought clear and picked, or after Done brought clear alone, and nothing is heard', async () => {
    const panels = [a!, b!, c!, hidden!]
    const sized = [{ ...a!, size: 'tall' as const }, b!, c!, hidden!]
    const seen = []
    for (const arranging of [true, false]) {
      const { it, now } = await pressed({ panels, arranging, notKept: lost(a!, { of: 'size' }) }, () => ({ panels: sized, notKept: null }), 'key')
      seen.push([...now, focus()])
      it.unmount()
    }
    // One whose panel is hidden by now leaves none to follow.
    const { now } = await pressed({ panels, notKept: lost(hidden!, { of: 'size' }) }, () => ({ panels: [a!, b!, c!, { ...hidden!, size: 'tall' }], notKept: null }))
    expect([...seen, now]).toEqual([[[a!.id], a!.title, '', `arrange-later of ${a!.id}`], [[a!.id], null, '', 'dashboard'], [[], b!.title, '']])
  })

  it('is followed after Done too, where it is said still, and leaves no tile picked as Edit begins again', async () => {
    const { it, now } = await pressed({ panels: [a!, b!, c!, hidden!], arranging: false, notKept: lost(a!, { of: 'order' }) }, () => ({ panels: ORDER, notKept: null }))
    it.props.arranging = true
    await nextTick()
    expect([now, picked(it)]).toEqual([[[a!.id], null, `${a!.title}: 3 of 3`], null])
  })

  it('moves nothing and picks no other where it leaves no tile to follow, as of one that is hidden, or where it is not taken', async () => {
    const panels = [a!, b!, c!, hidden!]
    const seen = []
    for (const [notKept, more] of [[lost(a!), { panels: [...away([a!]), b!, c!, hidden!], notKept: null }], [lost(hidden!, { of: 'order' }), { panels: [hidden!, a!, b!, c!], notKept: null }], [lost(b!, { of: 'order' }), {}]] as const) {
      const { it, now } = await pressed({ panels, notKept }, () => more)
      seen.push(now)
      it.unmount()
    }
    page = null
    expect(seen).toEqual(Array(3).fill([[], b!.title, '']))
  })
})

it('is noted, that a panel has gone, as a press asks for anything else, and as arranging begins or ends, and not as a tile is only picked', async () => {
  const [a, b, hidden] = [board('small')[0]!, unheard({ size: 'wide', rows: 3, blocks: [{ kind: 'questions', items: [{ number: 4, question: 'xq' }, { number: 9, question: 'xr' }] }] }), away(board('small'))[0]!]
  const it = await given({ panels: [a, b, hidden], arranging: true, notKept: lost(unheard(), { failure: 'unknown_panel' }) })
  const noted = async (act: () => unknown) => {
    const before = it.said.length
    await act()
    await nextTick()
    return it.said.slice(before).map(([what]) => what)
  }
  const press = (handle: string) => () => it.press(it.one(handle)!)
  const seen = []
  for (const act of [() => it.press(it.pick(a.id)), press('arrange-later'), press('arrange-wide'), press('arrange-hide'), () => it.press(it.one('not-shown')!.querySelector<HTMLElement>('[data-panel]')!), () => (it.props.arranging = false), () => it.press(it.tile(b.id).querySelector('button')!), () => it.press(it.tile(b.id).querySelector<HTMLElement>('[data-testid=tile-rows] button')!), () => (it.props.arranging = true)]) seen.push(await noted(act))
  // Of one that can be asked for again, nothing but that.
  it.props.notKept = lost(b)
  await nextTick()
  seen.push(await noted(() => (it.props.arranging = false)))
  expect(seen).toEqual([[], ['noted', 'arrange'], ['noted', 'size'], ['noted', 'choose'], ['noted', 'choose'], ['noted'], ['noted', 'open'], ['noted', 'reply'], ['noted'], []])
})

describe('what is not shown', () => {
  const groups = (it: Stand) => it.all('not-shown-group').map((group) => [heard(group.querySelector('h3')), ...[...group.querySelectorAll('[data-panel]')].map((panel) => heard(panel))])

  it('stands under a heading for each kind of tool, in the registry’s order, those of the server’s own under Theophilus, and a tool of no kind known here last, under its own; each by title', async () => {
    const of = (kind: string | null, title: string, tool: string | null = 'xtool') => unheard({ kind, title, tool, shown: false })
    const it = await given({ panels: [of('xkind', 'xe'), of('own', 'xd'), of(null, 'xc', null), of('built-in', 'xb'), of('account', 'xz'), of('account', 'xa'), of('module', 'xm'), of('connection', 'xf')], arranging: true })
    expect(groups(it)).toEqual([['Installed services 1', 'xm'], ['Account connectors 2', 'xa', 'xz'], ['Connections 1', 'xf'], ['Built-in tools 1', 'xb'], ['Theophilus 2', 'xc', 'xd'], ['Other tools 1', 'xe']])
  })

  // Which is so of every panel, so that none is asked which it is.
  it('says right under its heading, once, where new questions are asked while a panel of them is hidden, by the agent’s name or without one, and nothing of it as the page is read or where nothing is hidden', async () => {
    const [shown, one, two] = [...board('small'), ...away(board('small', 'small'))]
    const says = (it: Stand) => {
      const heading = it.one('not-shown')?.querySelector('h2')
      const words = [...it.root.querySelectorAll('p')].filter((each) => heard(each)!.startsWith('While a panel'))
      return [words.map(heard), words.length > 0 && heading?.nextElementSibling === words[0]]
    }
    const seen = []
    for (const [agent, arranging, panels] of [['Lark', true, [shown!, one!, two!]], ['', true, [one!]], ['Lark', false, [shown!, one!, two!]], ['Lark', true, [shown!]]] as const) {
      const it = await given({ panels, agent, arranging })
      seen.push(says(it))
      it.unmount()
    }
    page = null
    const sentence = (who: string) => [[`While a panel with questions for you is hidden, ${who} asks new ones in the conversation.`], true]
    expect(seen).toEqual([sentence('Lark'), sentence('the agent'), [[], false], [[], false]])
  })

  it('is closed to its heading past twelve of a kind, and open at twelve', async () => {
    const many = (kind: string, count: number) => Array.from({ length: count }, () => unheard({ kind, shown: false }))
    const it = await given({ panels: [...many('account', 13), ...many('connection', 12)], arranging: true })
    const count = () => it.all('not-shown-group').map((group) => group.querySelectorAll('[data-panel]').length)
    const closed = count()
    await it.press(it.all('not-shown-group')[0]!.querySelector('button')!)
    expect([closed, count()]).toEqual([[0, 12], [13, 12]])
  })

  it('asks for a panel to be shown, which then stands where the order has it, and is picked', async () => {
    const [a, b, hidden] = [...board('small', 'small'), ...away(board('small'))]
    const it = await given({ panels: [a!, hidden!, b!], arranging: true })
    await it.press(it.one('not-shown')!.querySelector<HTMLElement>('[data-panel]')!)
    expect([it.said, drawn(it), picked(it), it.all('not-shown').length]).toEqual([[['choose', hidden!.id, true]], [a!.id, hidden!.id, b!.id], hidden!.title, 0])
  })
})

describe('the focus', () => {
  it('goes from a tile picked by a key to the bar’s first control that moves it, along the bar by the arrows, and back to the tile by Escape', async () => {
    const it = await given({ panels: board('small', 'small'), arranging: true })
    const [first, last] = idsOf(it.props.panels)
    const seen = []
    await it.press(it.pick(last!), 'key')
    seen.push(focus())
    await key(it, 'ArrowRight')
    seen.push(focus())
    await key(it, 'Escape')
    seen.push(focus())
    // The one that is first has nothing earlier.
    await it.press(it.pick(first!), 'key')
    seen.push(focus())
    expect(seen).toEqual([`arrange-first of ${last}`, `arrange-earlier of ${last}`, `tile-pick of ${last}`, `arrange-later of ${first}`])
  })

  it('goes to what hides it where no move acts, as for a tile that is alone, and stays on a tile that a pointer picks', async () => {
    const it = await given({ panels: board('small'), arranging: true })
    const { id } = it.props.panels[0]!
    it.pick(id).focus()
    await it.press(it.pick(id))
    const pointed = focus()
    await it.press(it.pick(id))
    await it.press(it.pick(id), 'key')
    expect([pointed, focus()]).toEqual([`tile-pick of ${id}`, `arrange-hide of ${id}`])
  })

  it('stays on a step or a size, though it is off after', async () => {
    const it = await given({ panels: board('small', 'small'), arranging: true })
    const [, last] = idsOf(it.props.panels)
    await it.press(it.pick(last!), 'key')
    const seen = []
    for (const control of ['arrange-first', 'arrange-tall']) {
      await it.press(it.one(control)!, 'key')
      seen.push([focus(), off(it).includes('first')])
    }
    expect(seen).toEqual([[`arrange-first of ${last}`, true], [`arrange-tall of ${last}`, true]])
  })

  it('goes from what hides a tile to the tile that comes next as they are drawn, to the one before the last, and to the first that is not shown; and from what shows one to its tile', async () => {
    const [a, wide, b] = board('small', 'wide', 'small')
    const it = await given({ panels: [a!, wide!, b!], arranging: true })
    const seen = []
    // Drawn a, b and the wide one.
    for (const { id } of [b!, wide!, a!]) {
      await it.press(it.pick(id))
      await it.press(it.one('arrange-hide')!, 'key')
      seen.push(focus())
    }
    await it.press(document.activeElement as HTMLElement, 'key')
    seen.push(focus())
    // Which of the three is the first there, by its kind and its title, it says.
    const shown = seen[2]!.split(' of ').at(-1)
    expect(seen).toEqual([`tile-pick of ${wide!.id}`, `tile-pick of ${a!.id}`, expect.stringMatching(/^Show .* of /), `tile-pick of ${shown}`])
  })

  it('goes, as the panel picked goes while the bar has it, to the next tile', async () => {
    const it = await given({ panels: board('small', 'small', 'small'), arranging: true })
    const [one, two, three] = it.props.panels
    await it.press(it.pick(two!.id), 'key')
    const before = focus()
    it.props.panels = [one!, three!]
    await nextTick()
    expect([before, focus(), it.all('arrange-bar').length]).toEqual([`arrange-first of ${two!.id}`, `tile-pick of ${three!.id}`, 0])
  })

  it('is, once a tile that had it is let go or put back, on the control that picks that tile', async () => {
    const it = await given({ panels: board('small', 'small') })
    const { id } = it.props.panels[0]!
    vi.useFakeTimers()
    const seen = []
    for (const go of [() => it.point(window, 'pointerup'), () => window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' })), () => it.point(window, 'pointercancel')]) {
      Object.assign(it.props, { arranging: false })
      await nextTick()
      const title = it.tile(id).querySelector('button')!
      title.focus()
      it.point(title, 'pointerdown', 20, 20)
      await vi.advanceTimersByTimeAsync(510)
      // As a browser takes it from what is inert, once that is drawn.
      title.blur()
      const held = focus()
      go()
      await vi.advanceTimersByTimeAsync(80)
      seen.push([held, focus()])
      it.point(window, 'pointerup')
    }
    expect(seen).toEqual(Array.from({ length: 3 }, () => ['nothing', `tile-pick of ${id}`]))
  })

  it('goes from the Edit of a page where nothing is shown to the first panel that is not', async () => {
    const [panel] = away(board('small'))
    const it = await given({ panels: [panel] })
    await it.press(it.one('dashboard-empty')!.parentElement!.querySelector('button')!, 'key')
    expect(focus()).toMatch(new RegExp(`^Show .* of ${panel.id}$`))
  })

  it('stays in the page as what asked for all of it again goes', async () => {
    const it = await given({ panels: board('small').map((panel) => ({ ...panel, failure: 'unreachable', unanswered: true })) })
    const { id } = it.props.panels[0]!
    it.one('dashboard-notice')!.querySelector('button')!.focus()
    it.props.panels = it.props.panels.map((panel) => ({ ...panel, failure: null, unanswered: false }))
    await nextTick()
    const seen = [focus()]
    // And, from what asks again for a change, in the bar under it.
    Object.assign(it.props, { arranging: true, notKept: lost(it.props.panels[0]!) })
    await nextTick()
    await it.press(it.pick(id))
    it.one('dashboard-refused')!.querySelector('button')!.focus()
    it.props.notKept = null
    await nextTick()
    expect([...seen, focus()]).toEqual(['dashboard', `arrange-hide of ${id}`])
  })
})

// A press as a browser makes one, at this moment: a pointer's, or Enter's, whose
// click comes of the key unless that is refused.
function press(element: HTMLElement, by: 'pointer' | 'key' = 'pointer', more: KeyboardEventInit = {}) {
  const send = (event: Event) => {
    Object.defineProperty(event, 'timeStamp', { value: performance.now() })
    return element.dispatchEvent(event)
  }
  const of = { bubbles: true, cancelable: true }
  if (by === 'pointer') {
    send(new PointerEvent('pointerdown', of))
    send(new MouseEvent('mousedown', { ...of, detail: 1 }))
    send(new MouseEvent('click', { ...of, detail: 1 }))
  } else if (send(new KeyboardEvent('keydown', { ...of, key: 'Enter', ...more }))) send(new MouseEvent('click', of))
}

describe('the top', () => {
  // By the clock that the first moments are counted by.
  beforeEach(() => void vi.useFakeTimers({ toFake: ['performance'] }))
  it('has the way back, the page’s name as its one heading, and Edit, whose place and focus Done takes', async () => {
    const props = reactive({ arranges: true, arranging: false, saving: false, passing: false })
    const said: string[] = []
    const { root, unmount } = await mount(() => h(DashboardTop, { ...props, onBack: () => said.push('back'), onEdit: () => said.push('edit'), onDone: () => said.push('done') }))
    const control = () => root.querySelector<HTMLElement>('[data-testid=dashboard-edit]')
    const now = () => [[...root.querySelectorAll('h1')].map(heard), control()?.getAttribute('aria-label') ?? heard(control()), root.querySelector('[data-testid=dashboard-back]')?.getAttribute('aria-label') ?? null, control()?.querySelector('[data-slot=spinner]') !== null, heard(root.querySelector('[role=status]'))]
    const seen = [now()]
    const edit = control()!
    root.querySelector<HTMLElement>('[data-testid=dashboard-back]')!.click()
    edit.focus()
    press(edit)
    Object.assign(props, { arranging: true, saving: true })
    await nextTick()
    seen.push(now())
    const isOne = [control() === edit, document.activeElement === edit]
    vi.advanceTimersByTime(400)
    press(edit)
    // From the way back, which is away while the page is arranged.
    Object.assign(props, { arranging: false, saving: false })
    await nextTick()
    root.querySelector<HTMLElement>('[data-testid=dashboard-back]')!.focus()
    props.arranging = true
    await nextTick()
    isOne.push(document.activeElement === edit)
    props.arranges = false
    await nextTick()
    const none = control()
    unmount()
    expect(seen).toEqual([[['Dashboard'], 'Edit dashboard', 'Back to the conversation', false, ''], [['Edit dashboard'], 'Done', null, true, 'Saving…']])
    expect([said, isOne, none]).toEqual([['back', 'edit', 'done'], [true, true, true], null])
  })

  // A double tap on either would undo itself.
  it.each([['a pointer', 'pointer'], ['a key', 'key']] as const)('takes no press by %s in the first moments of Edit as it becomes Done, nor of Done as it becomes Edit, and one from then on', async (_by, by) => {
    const props = reactive({ arranges: true, arranging: false })
    const said: string[] = []
    const { root, unmount } = await mount(() => h(DashboardTop, { ...props, onEdit: () => (said.push('edit'), (props.arranging = true)), onDone: () => (said.push('done'), (props.arranging = false)) }))
    const control = root.querySelector<HTMLElement>('[data-testid=dashboard-edit]')!
    const seen = []
    for (const after of [0, 200, 199, 1, 399, 1]) {
      vi.advanceTimersByTime(after)
      press(control, by)
      await nextTick()
      seen.push(said.length)
    }
    unmount()
    expect([seen, said]).toEqual([[1, 1, 1, 2, 2, 3], ['edit', 'done', 'edit']])
  })

  it('is pressed once by a key that is held down, whatever it becomes meanwhile', async () => {
    const props = reactive({ arranges: true, arranging: false })
    const said: string[] = []
    const { root, unmount } = await mount(() => h(DashboardTop, { ...props, onEdit: () => (said.push('edit'), (props.arranging = true)), onDone: () => (said.push('done'), (props.arranging = false)) }))
    const control = root.querySelector<HTMLElement>('[data-testid=dashboard-edit]')!
    press(control, 'key')
    for (let time = 0; time < 20; time += 1) {
      vi.advanceTimersByTime(60)
      press(control, 'key', { repeat: true })
      await nextTick()
    }
    unmount()
    expect([said, props.arranging]).toEqual([['edit'], true])
  })
})
