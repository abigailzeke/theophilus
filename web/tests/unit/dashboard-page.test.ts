// The dashboard's page (DashboardPage.vue), as jsdom sees it, over panels of
// tools nobody has heard of: what it says of each thing that is pressed, lifted
// or let go; that it draws what it is given and nothing it has only asked for;
// each of its states; what each tile is told; and that a tile that is carried
// has nothing worked out again. What the bar does is held by
// dashboard-arrange.test.ts, and how the page looks and stands still, by
// e2e/kit/dashboard-page.mjs.

import { nextTick } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { glanceOf } from '../../src/lib/glance'
import { idsOf } from '../../src/lib/place'
import { away, board, focus, layOut, lost, stand, standHigh, unheard } from './dashboard-stand'

vi.mock('../../src/lib/glance', async (original) => {
  const glance = await original<typeof import('../../src/lib/glance')>()
  return { ...glance, glanceOf: vi.fn(glance.glanceOf) }
})

type Stand = Awaited<ReturnType<typeof stand>>
let page: Stand | null = null
const given = async (...of: Parameters<typeof stand>) => (page = await stand(...of))
beforeEach(() => layOut())
afterEach(() => {
  page?.unmount()
  page = null
  vi.useRealTimers()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

const words = (element: Element | null) => element?.textContent?.replace(/[\u2068\u2069]/g, '').trim() ?? null
const drawn = ({ all }: Stand) => all('dashboard-tile').map((tile) => tile.dataset.panel)
const EARLIER = new Date(2027, 3, 15, 7, 56)
const asked = (numbers: readonly number[]) => ({ size: 'wide', rows: 3, blocks: [{ kind: 'questions', items: numbers.map((number) => ({ number, question: `xq${number}` })) }] }) as const

describe('the page as it is read', () => {
  it('has a tile for each panel that is shown, in the dashboard’s order, and says which was pressed, and which question of which', async () => {
    const panels = [unheard(), ...away([unheard()]), unheard(asked([4, 9])), unheard()]
    const it = await given({ panels })
    await it.press(it.tile(panels[3]!.id).querySelector('button')!)
    const replies = [...it.tile(panels[2]!.id).querySelectorAll<HTMLElement>('[data-testid=tile-rows] button')]
    await it.press(replies[1]!)
    expect([drawn(it).toSorted(), replies.length, it.said]).toEqual([[panels[0]!.id, panels[2]!.id, panels[3]!.id].toSorted(), 2, [['open', panels[3]!.id], ['reply', { panel: panels[2]!.id, number: 9 }]]])
  })

  it('has no question that can be pressed where no replies are taken', async () => {
    const panel = unheard(asked([4]))
    const it = await given({ panels: [panel], takesReplies: false })
    expect(it.tile(panel.id).querySelectorAll('[data-testid=tile-rows] button').length).toBe(0)
  })

  it('tells a tile the same array of the questions quoted of it for as long as they are the same, whatever else is quoted', async () => {
    const [one, other] = [unheard(asked([4, 9])), unheard(asked([4]))]
    const it = await given({ panels: [one, other], quoted: [{ panel: one.id, number: 9 }, { panel: one.id, number: 4 }] })
    const told = (id: string) => (it.tile(id).querySelector('[data-testid=panel-tile]') as unknown as { __vueParentComponent: { props: { quoted: readonly number[] } } }).__vueParentComponent.props.quoted
    const [first, none] = [told(one.id), told(other.id)]
    it.props.quoted = [{ panel: one.id, number: 4 }, { panel: other.id, number: 4 }, { panel: one.id, number: 9 }]
    await nextTick()
    const same = [told(one.id) === first, [...told(other.id)]]
    it.props.quoted = [{ panel: one.id, number: 4 }]
    await nextTick()
    expect([[...first], [...none], same, [...told(one.id)], told(other.id) === none]).toEqual([[4, 9], [], [true, [4]], [4], true])
  })

  it('draws a wide tile as a small one on a wall of one column', async () => {
    const wide = { size: 'wide', state: null, tool: null, lead: 'time', blocks: [{ kind: 'list', items: [{ title: 'xa', time: '2027-04-15T18:30:00Z' }] }] }
    const figure = async () => {
      const it = await given({ panels: [unheard(wide)] })
      const has = [it.tile(it.props.panels[0]!.id).querySelector('.text-figure') !== null, it.tile(it.props.panels[0]!.id).querySelector('.text-lead') !== null]
      it.unmount()
      return has
    }
    const two = await figure()
    vi.restoreAllMocks()
    layOut('one')
    expect([two, await figure()]).toEqual([[true, false], [false, true]])
    page = null
  })
})

describe('the states of the page', () => {
  it('reads: tiles as shapes, two columns of them on a phone, and that it is loading is heard', async () => {
    const it = await given({ phase: 'reading', panels: [] })
    expect([it.one('dashboard-loading')!.children.length, it.all('dashboard-tile').length, words(it.root.querySelector('[role=status]'))]).toEqual([8, 0, 'Loading…'])
  })

  it.each([
    ['unreachable', 'Could not load the dashboard. The server is not responding.'],
    ['a word nobody has said', 'Could not load the dashboard.'],
  ])('could not be read, for %s: why, and what asks again', async (failure, says) => {
    const it = await given({ phase: 'failed', failure, panels: [] })
    await it.press(it.one('dashboard-failed')!.querySelector('button')!)
    expect([words(it.one('dashboard-failed')!.querySelector('[role=alert]')), it.said]).toEqual([says, [['retry']]])
  })

  const missed = { failure: 'xfailure', at: EARLIER }
  const never = { failure: 'xfailure', at: null, blocks: [] }
  it.each([
    ['none', [{}, {}, {}], null],
    ['one', [missed, {}, {}], null],
    ['two', [missed, {}, missed], '2 panels could not be refreshed.'],
    ['two, one of them never read', [missed, {}, never], '2 panels could not be loaded.'],
    // Why these have nothing is how their tool stands, which is no failure.
    ['one, beside tools that need the user', [missed, { ...never, state: 'needs sign-in' }, { ...never, state: 'failed' }], null],
  ])('says once how many could not be read, of %s', async (_how, panels, says) => {
    const it = await given({ panels: panels.map((more) => unheard(more)) })
    expect(words(it.one('dashboard-notice')?.querySelector('[role=alert]') ?? null)).toBe(says)
    if (says === null) return
    // Each tile keeps its own mark.
    expect(it.all('tile-failed').length).toBe(2)
    const retry = () => it.one('dashboard-notice')!.querySelector('button')!
    await it.press(retry())
    it.props.refreshing = true
    await nextTick()
    await it.press(retry())
    expect([it.said, retry().getAttribute('aria-disabled'), retry().querySelector('[data-slot=spinner]') !== null]).toEqual([[['retry']], 'true', true])
  })

  it.each([['over the tiles', false], ['at the page’s foot', true]])('says that it is refreshing while its Retry is held, %s, in a status that was there before, and nothing by it before or after', async (_where, arranging) => {
    const it = await given({ panels: [missed, missed].map((more) => unheard(more)), arranging })
    const status = it.one('dashboard-notice')!.querySelector('[role=status]')
    const heard = [words(status)]
    for (const refreshing of [true, false]) {
      it.props.refreshing = refreshing
      await nextTick()
      heard.push(words(status))
    }
    expect([heard, status!.isConnected, words(it.one('dashboard-notice')!.querySelector('[role=alert]'))]).toEqual([['', 'Refreshing…', ''], true, '2 panels could not be refreshed.'])
  })

  it('says once that the server was not reached, and when the last of the panels was read, and no tile says either', async () => {
    const silent = { failure: 'unreachable', unanswered: true }
    const it = await given({ panels: [unheard({ ...silent, at: new Date(2027, 3, 14, 9) }), unheard({ ...silent, at: EARLIER }), ...away([unheard({ ...silent, at: null })])] })
    expect([words(it.one('dashboard-notice')!.querySelector('[role=alert]')), it.all('tile-failed').length, it.all('tile-cause').length]).toEqual(['The server is not responding. As of today at 07:56.', 0, 0])
  })

  it('knows that the server was not reached from panels that are not shown alone, where nothing is shown', async () => {
    const it = await given({ panels: away([unheard({ failure: 'unreachable', unanswered: true, at: EARLIER })]) })
    expect([words(it.one('dashboard-notice')!.querySelector('[role=alert]')), words(it.one('dashboard-empty'))]).toEqual(['The server is not responding. As of today at 07:56.', 'No panels are shown.'])
  })

  // Over the tiles it would take each of them down by its own height.
  it('says it at the foot while it is arranged, over the bar or by itself, and over the tiles again as it is read', async () => {
    const silent = { failure: 'unreachable', unanswered: true, at: EARLIER }
    const panels = [unheard(silent), unheard(silent)]
    const it = await given({ panels })
    const isAtFoot = () => it.all('dashboard-notice').map((notice) => notice.closest('[data-testid=dashboard-foot]') !== null)
    const seen = [isAtFoot()]
    it.props.arranging = true
    await nextTick()
    seen.push(isAtFoot())
    expect(it.one('dashboard-notice')!.compareDocumentPosition(it.one('arrange-hint')!) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    await it.press(it.one('dashboard-notice')!.querySelector('button')!)
    it.props.panels = away(panels)
    await nextTick()
    seen.push(isAtFoot())
    it.props.arranging = false
    await nextTick()
    expect([[...seen, isAtFoot()], it.said]).toEqual([[[false], [true], [true], [false]], [['retry']]])
  })

  // As arranging ends, a place over the tiles would take each of them down.
  it('stays at the foot until it goes, after Done too, where it came while the page was arranged; and one that comes as the page is read again stands over the tiles', async () => {
    const it = await given({ panels: [unheard(), unheard()], arranging: true })
    const isAtFoot = () => it.all('dashboard-notice').map((notice) => notice.closest('[data-testid=dashboard-foot]') !== null)
    const [well, silent] = [false, true].map((is) => it.props.panels.map((panel) => ({ ...panel, ...(is && { failure: 'unreachable', unanswered: true, at: EARLIER }) })))
    const seen = []
    for (const change of [{ panels: silent }, { arranging: false }, { arranging: true }, { arranging: false }, { panels: well }, { panels: silent }]) {
      Object.assign(it.props, change)
      await nextTick()
      seen.push(isAtFoot())
    }
    expect(seen).toEqual([[true], [true], [true], [true], [], [false]])
  })

  it('leaves its room over the tiles for as long as the page is arranged, though it goes meanwhile, and none once that ends, or as it goes from there while the page is read', async () => {
    vi.spyOn(HTMLElement.prototype, 'offsetHeight', 'get').mockImplementation(function (this: HTMLElement) {
      return this.querySelector(':scope > [data-testid=dashboard-notice]') ? 94 : 0
    })
    const it = await given({ panels: [unheard(), unheard()] })
    const [well, silent] = [false, true].map((is) => it.props.panels.map((panel) => ({ ...panel, ...(is && { failure: 'unreachable', unanswered: true, at: EARLIER }) })))
    const room = () => {
      const above = it.one('dashboard')!.firstElementChild as HTMLElement
      return [above.style.minHeight, above.contains(it.one('dashboard-notice') ?? document.body)]
    }
    const seen = []
    for (const change of [{ panels: silent }, { arranging: true }, { arranging: false }, { arranging: true }, { panels: well }, { arranging: false }, { panels: silent }, { panels: well }, { panels: silent }, { notKept: lost(it.props.panels[0]!) }, { notKept: null }, { panels: well }]) {
      Object.assign(it.props, change)
      await nextTick()
      seen.push(room())
    }
    const [OVER, NONE, LEFT] = [['0px', true], ['0px', false], ['94px', false]]
    expect(seen).toEqual([OVER, LEFT, OVER, LEFT, LEFT, NONE, OVER, NONE, OVER, NONE, NONE, NONE])
  })

  // Two would stand over Done on a small phone, in large text.
  it('says one thing at a time, of one control: that a change was not kept in place of how many could not be read, together with a server that was not reached for as long as that is so, and by itself then', async () => {
    const panels = [unheard(missed), unheard(missed)]
    const it = await given({ panels, arranging: true })
    const said = () => [...it.root.querySelectorAll('[role=alert]')].map(words)
    const silent = (is: boolean) => panels.map((panel) => ({ ...panel, ...(is && { failure: 'unreachable', unanswered: true }) }))
    const seen = []
    const notKept = lost(panels[0]!, { failure: 'newer_version' })
    for (const change of [{}, { notKept }, { panels: silent(true) }, { notKept: null }, { notKept }, { panels: silent(false) }]) {
      Object.assign(it.props, change)
      await nextTick()
      seen.push(said())
      await it.press(it.root.querySelector<HTMLElement>('[data-slot=alert] button')!)
    }
    const [MISSED, NEWER, SILENT] = ['2 panels could not be refreshed.', 'The dashboard was saved by a newer version of Theophilus, and this version cannot change it.', 'The server is not responding. As of today at 07:56.']
    expect(seen).toEqual([[MISSED], [NEWER], [`Could not save the change. ${SILENT}`], [SILENT], [`Could not save the change. ${SILENT}`], [NEWER]])
    expect(it.said).toEqual([['retry'], ['again'], ['again'], ['retry'], ['again'], ['again']])
  })

  it.each([
    ['the order, of panels that have changed', { of: 'order', failure: 'unknown_panel' }, 'The panels have changed. Try again.'],
    ['the order, for a reason with no words here', { of: 'order' }, 'Could not save the change.'],
    ['a panel, for a settings file', { failure: 'settings_unreadable' }, 'Could not save the change. The settings file cannot be read.'],
    ['a panel, for a server that is reached again', { failure: 'unreachable' }, 'Could not save the change.'],
  ] as const)('says why a change was not kept by what that was of: %s', async (_what, more, says) => {
    const [panel] = board('small')
    const it = await given({ panels: [panel], arranging: true, notKept: lost(panel, more) })
    expect(words(it.one('dashboard-refused')!.querySelector('[role=alert]'))).toBe(says)
  })

  it('says of a panel that has gone, by its title, only that it has, with nothing to press; and while the server is not reached the server alone, with its time and its Retry, of which nothing is noted', async () => {
    const panels = board('small', 'small')
    const [gone, silent] = [unheard({ title: 'Notes' }), panels.map((panel) => ({ ...panel, failure: 'unreachable', unanswered: true, at: EARLIER }))]
    for (const isArranging of [true, false]) {
      const it = await given({ panels: silent, arranging: isArranging, notKept: lost(gone, { failure: 'unknown_panel' }), refreshing: true })
      const now = () => [words(it.root.querySelector('[role=alert]')), it.root.querySelector('[data-slot=alert] button') !== null]
      const seen = [now()]
      expect(it.root.querySelector('[data-slot=alert] [aria-disabled=true] [data-slot=spinner]')).not.toBeNull()
      it.props.refreshing = false
      await nextTick()
      await it.press(it.root.querySelector<HTMLElement>('[data-slot=alert] button')!)
      if (!isArranging) await it.press(it.tile(panels[0]!.id).querySelector('button')!)
      const unread = [...it.said]
      it.props.panels = panels
      await nextTick()
      seen.push(now())
      const before = it.said.length
      it.props.arranging = !isArranging
      await nextTick()
      const NOTED = [['noted']]
      expect([seen, unread, it.said.slice(before)]).toEqual([[['The server is not responding. As of today at 07:56.', true], ['Notes is no longer on the dashboard.', false]], isArranging ? [['retry']] : [['retry'], ['open', panels[0]!.id]], NOTED])
      it.unmount()
    }
    page = null
  })

  it('says that nothing is shown, with Edit where arranging is offered', async () => {
    const it = await given({ panels: away([unheard()]) })
    const edit = () => it.one('dashboard-empty')!.parentElement!.querySelector('button')
    await it.press(edit()!)
    const begun = [it.said, edit(), it.all('not-shown').length]
    Object.assign(it.props, { arranging: false, arranges: false })
    await nextTick()
    expect([begun, edit(), it.all('not-shown').length]).toEqual([[[['edit']], null, 1], null, 0])
  })
})

describe('a tile that is lifted', () => {
  const LONG = 500
  const SHORT = 250
  // Rests a finger on something in a tile for a time.
  const rest = async (it: Stand, on: HTMLElement, time: number) => {
    it.point(on, 'pointerdown', 20, 20)
    await vi.advanceTimersByTimeAsync(time)
  }
  const isHeld = (it: Stand) => it.root.querySelector('[data-slot=wall-place]')?.parentElement?.querySelector<HTMLElement>('[data-panel]')?.dataset.panel ?? null
  // Down past what stands under it, as the wall's grid has it.
  const carry = async (it: Stand, x: number, y: number) => {
    it.point(window, 'pointermove', x, y)
    await vi.advanceTimersByTimeAsync(120)
  }
  const letGo = async (it: Stand) => {
    it.point(window, 'pointerup')
    await vi.advanceTimersByTimeAsync(80)
  }

  it('begins arranging after a longer rest than one takes while that goes on, and stays in the hand, with what the finger came down on still in the page', async () => {
    const panels = [unheard(asked([4])), ...board('small', 'small')]
    const it = await given({ panels })
    vi.useFakeTimers()
    const { id } = panels[0]!
    const question = it.tile(id).querySelector<HTMLElement>('[data-testid=tile-rows] button')!
    const wall = it.root.querySelector('[data-slot=wall]')
    await rest(it, question, LONG - 10)
    const before = isHeld(it)
    await vi.advanceTimersByTimeAsync(20)
    const lifted = [isHeld(it), it.said, question.isConnected, question.closest('[inert]') !== null, it.root.querySelector('[data-slot=wall]') === wall]
    await letGo(it)
    await rest(it, it.pick(panels[1]!.id), SHORT + 10)
    expect([before, lifted, isHeld(it)]).toEqual([null, [id, [['edit']], true, true, true], panels[1]!.id])
  })

  it('is lifted by nothing, and no Edit is there, where arranging is not offered', async () => {
    const [panel] = board('small')
    const it = await given({ panels: [panel], arranges: false, arranging: true })
    vi.useFakeTimers()
    await rest(it, it.tile(panel.id).querySelector('button')!, LONG * 2)
    expect([isHeld(it), it.said, it.all('tile-pick').length, it.all('dashboard-foot').length]).toEqual([null, [], 0, 0])
  })

  it('asks, let go elsewhere, for the order of every panel with that one moved, and says which, is the one picked, and is heard where it stands once that is given', async () => {
    const [one, two, three, hidden] = [...board('small', 'small', 'small'), ...away(board('small'))]
    const it = await given({ panels: [one!, hidden!, two!, three!], arranging: true })
    vi.useFakeTimers()
    await rest(it, it.pick(one!.id), SHORT + 10)
    const isDrawn = () => getComputedStyle(it.one('arrange-bar')!.parentElement!).display !== 'none'
    const lifted = [isDrawn(), it.pick(one!.id).closest('[inert]') !== null]
    await carry(it, 20, 200)
    await letGo(it)
    expect(it.said).toEqual([['arrange', [hidden!.id, two!.id, three!.id, one!.id], one!.id]])
    // It stays under the finger that let it go.
    expect(Element.prototype.scrollIntoView).not.toHaveBeenCalled()
    expect([lifted, isDrawn(), it.pick(one!.id).getAttribute('aria-pressed'), words(it.one('dashboard-said'))]).toEqual([[false, true], true, 'true', `${one!.title}: 3 of 3`])
  })

  it('has all that stands at the page’s foot give way to it, and be there again once it is let go or put back', async () => {
    const missed = { failure: 'xfailure', at: EARLIER }
    const it = await given({ panels: [unheard(missed), unheard(missed)], arranging: true })
    vi.useFakeTimers()
    const isDrawn = (handle: string) => {
      for (let at: HTMLElement | null = it.one(handle); at; at = at.parentElement) if (getComputedStyle(at).display === 'none') return false
      return it.one(handle) !== null
    }
    const seen = []
    for (const [notKept, handle] of [[null, 'dashboard-notice'], [lost(it.props.panels[0]!), 'dashboard-refused']] as const) for (const go of [() => it.point(window, 'pointerup'), () => window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))]) {
      it.props.notKept = notKept
      await rest(it, it.pick(it.props.panels[0]!.id), SHORT + 10)
      seen.push([handle, 'arrange-bar'].map(isDrawn))
      go()
      await vi.advanceTimersByTimeAsync(80)
      seen.push([handle, 'arrange-bar'].map(isDrawn))
      await letGo(it)
    }
    expect(seen).toEqual([false, true, false, true, false, true, false, true].map((is) => [is, is]))
  })

  it('takes with it what is said of a panel that has gone, as it is lifted, and leaves what comes of one while it is in the hand, which nobody has seen, though arranging ends', async () => {
    const panels = board('small', 'small', 'small')
    const notKept = lost(unheard(), { failure: 'unknown_panel' })
    const it = await given({ panels, arranging: true, notKept })
    vi.useFakeTimers()
    const { id } = panels[0]!
    const lift = () => rest(it, it.pick(id), SHORT + 10)
    const noted = () => it.said.filter(([what]) => what === 'noted').length
    await lift()
    const seen = [noted()]
    it.props.notKept = null
    for (const ends of [() => carry(it, 20, 200), async () => void (it.props.arranging = false)]) {
      await vi.advanceTimersByTimeAsync(20)
      it.props.notKept = notKept
      await vi.advanceTimersByTimeAsync(20)
      await ends()
      await letGo(it)
      seen.push(noted())
      Object.assign(it.props, { arranging: true, notKept: null })
      await vi.advanceTimersByTimeAsync(20)
      await lift()
    }
    expect([seen, it.said.some(([what]) => what === 'arrange')]).toEqual([[1, 1, 1], true])
  })

  it('goes home where its order is not taken, of which nothing is heard, and asks for none where it is let go at home', async () => {
    const panels = board('small', 'small', 'small')
    const it = await given({ panels, arranging: true }, false)
    vi.useFakeTimers()
    const { id } = panels[0]!
    await rest(it, it.pick(id), SHORT + 10)
    await carry(it, 20, 200)
    const carried = drawn(it)
    await letGo(it)
    const [asks, home] = [it.said.length, drawn(it)]
    await rest(it, it.pick(id), SHORT + 10)
    await letGo(it)
    expect([carried.at(-1), asks, home, it.said.length, words(it.one('dashboard-said'))]).toEqual([id, 1, idsOf(panels), 1, ''])
  })

  it('asks for nothing where Escape puts it back, and is picked', async () => {
    const panels = board('small', 'small', 'small')
    const it = await given({ panels, arranging: true })
    vi.useFakeTimers()
    const { id } = panels[0]!
    await rest(it, it.pick(id), SHORT + 10)
    await carry(it, 20, 200)
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await vi.advanceTimersByTimeAsync(80)
    expect([it.said, drawn(it), it.pick(id).getAttribute('aria-pressed')]).toEqual([[], idsOf(panels), 'true'])
  })

  it('is put down as arranging ends with it in the hand, so that no order is asked for after that, the focus is on its tile, and none is picked as it begins again', async () => {
    const panels = board('small', 'small', 'small')
    const it = await given({ panels, arranging: true })
    vi.useFakeTimers()
    const { id } = panels[0]!
    it.pick(id).focus()
    await rest(it, it.pick(id), SHORT + 10)
    await carry(it, 20, 200)
    const carried = drawn(it)
    it.props.arranging = false
    await vi.advanceTimersByTimeAsync(80)
    const ended = [isHeld(it), drawn(it), focus()]
    await letGo(it)
    it.props.arranging = true
    await nextTick()
    expect([carried.at(-1), ended, it.said, it.all('tile-pick').map((pick) => pick.getAttribute('aria-pressed')), it.all('arrange-bar').length]).toEqual([id, [null, idsOf(panels), `tile-title of ${id}`], [], ['false', 'false', 'false'], 0])
  })

  // As where a change asked for before is lost while another tile is in the hand.
  it('that is held still stands where every order that comes meanwhile has it, and asks for nothing as it is let go, or put back', async () => {
    const panels = board('small', 'small', 'small', 'small')
    const [one, two, three, four] = panels
    const orders = [[two!, one!, three!, four!], [four!, two!, three!, one!], panels]
    for (const by of ['up', 'cancel']) {
      const it = await given({ panels: [three!, one!, two!, four!], arranging: true })
      vi.useFakeTimers()
      await rest(it, it.pick(one!.id), SHORT + 10)
      const seen = []
      for (const order of orders) {
        it.props.panels = order
        await vi.advanceTimersByTimeAsync(80)
        // A hand trembles.
        await carry(it, 25, 26)
        seen.push([isHeld(it), drawn(it)])
      }
      it.point(window, `pointer${by}`)
      await vi.advanceTimersByTimeAsync(80)
      expect([seen, it.said, drawn(it), it.pick(one!.id).getAttribute('aria-pressed'), words(it.one('dashboard-said'))]).toEqual([orders.map((order) => [one!.id, idsOf(order)]), [], idsOf(panels), 'true', ''])
      vi.useRealTimers()
      it.unmount()
    }
    page = null
  })

  // What a second finger does on a phone.
  it('is the one that is moved and picked though another is pressed while it is in the hand', async () => {
    const panels = board('small', 'small', 'small')
    const it = await given({ panels, arranging: true })
    vi.useFakeTimers()
    const [one, two, three] = idsOf(panels)
    await rest(it, it.pick(one!), SHORT + 10)
    it.pick(three!).dispatchEvent(new MouseEvent('click', { bubbles: true, detail: 1 }))
    await vi.advanceTimersByTimeAsync(20)
    const meanwhile = it.pick(three!).getAttribute('aria-pressed')
    await carry(it, 20, 200)
    await letGo(it)
    expect([meanwhile, it.said, it.pick(one!).getAttribute('aria-pressed'), it.pick(three!).getAttribute('aria-pressed')]).toEqual(['true', [['arrange', [two, three, one], one]], 'true', 'false'])
  })

  it('is put back and picked no longer where its panel goes meanwhile, and one that comes stands where it was given', async () => {
    const [one, two, three, later] = board('small', 'small', 'small', 'small')
    const it = await given({ panels: [one!, two!, three!], arranging: true })
    vi.useFakeTimers()
    await rest(it, it.pick(two!.id), SHORT + 10)
    it.props.panels = [one!, later!, three!]
    await vi.advanceTimersByTimeAsync(80)
    const gone = [isHeld(it), drawn(it), it.all('arrange-bar').length]
    await letGo(it)
    // And it is not the one picked if it comes back.
    it.props.panels = [one!, two!, three!]
    await vi.advanceTimersByTimeAsync(80)
    expect([gone, it.said, it.all('arrange-bar').length]).toEqual([[null, [one!.id, later!.id, three!.id], 0], [], 0])
  })

  it('has nothing of any panel worked out again while it is carried', async () => {
    const it = await given({ panels: board('small', 'tall', 'small', 'wide', 'small'), arranging: true })
    vi.useFakeTimers()
    await rest(it, it.pick(it.props.panels[0]!.id), SHORT + 10)
    const [before, order] = [vi.mocked(glanceOf).mock.calls.length, drawn(it).join()]
    for (const y of [150, 300, 450, 20]) await carry(it, 20 + y / 3, y)
    const orders = drawn(it).join()
    await carry(it, 200, 260)
    expect([before > 0, vi.mocked(glanceOf).mock.calls.length - before, order !== drawn(it).join() || order !== orders]).toEqual([true, 0, true])
  })
})

describe('the page’s height', () => {
  // The browser's own observer, which says of what it observes whether it is
  // seen.
  let seen: { target: Element; says: (height: number) => void } | null
  beforeEach(() => {
    seen = null
    vi.stubGlobal('IntersectionObserver', class {
      constructor(private readonly hear: (entries: unknown[]) => void) {}
      observe(target: Element) {
        seen = { target, says: (height) => this.hear([{ isIntersecting: height > 0, intersectionRect: { height } }]) }
      }
      disconnect() {
        seen = null
      }
    })
  })

  it('is never less than it was as a change is drawn while the page is arranged, until what is empty at its foot is out of sight', async () => {
    const it = await given({ panels: board('small', 'small', 'small'), arranging: true })
    const least = () => it.one('dashboard')!.style.minHeight
    standHigh(900)
    await it.press(it.pick(it.props.panels[1]!.id))
    const kept = [least(), it.one('dashboard')!.contains(seen!.target)]
    seen!.says(72)
    const still = least()
    seen!.says(0)
    const [gone, watched] = [least(), seen]
    // Kept again; and Done lets go of it at once.
    await it.press(it.one('arrange-hide')!)
    const again = least()
    it.props.arranging = false
    await nextTick()
    const done = least()
    // And so is it as the page is read, where an answer may come after Done.
    it.props.panels = [...it.props.panels].reverse()
    await nextTick()
    expect([kept, still, gone, watched, again, done, least()]).toEqual([['max(100%, 900px)', true], 'max(100%, 900px)', '', null, 'max(100%, 900px)', '', 'max(100%, 900px)'])
  })

  it('is kept across what the page itself changes, the panels, the pick and a refusal, and not as it is drawn again for anything else', async () => {
    const it = await given({ panels: board('small', 'small'), arranging: true })
    const least = () => it.one('dashboard')!.style.minHeight
    standHigh(900)
    const kept = []
    for (const change of [{ now: new Date(2027, 3, 15, 8, 17) }, { quoted: [{ panel: it.props.panels[0]!.id, number: 4 }] }, { panels: [...it.props.panels].reverse() }, { notKept: lost(it.props.panels[0]!) }, { notKept: null }]) {
      Object.assign(it.props, change)
      await nextTick()
      kept.push(least())
      seen?.says(0)
    }
    await it.press(it.pick(it.props.panels[0]!.id))
    expect([...kept, least()]).toEqual(['', '', ...Array.from({ length: 4 }, () => 'max(100%, 900px)')])
  })

  it('is let go of as the page is given another width, as by a phone that is turned, and not as it is only made higher', async () => {
    const heard = new Map<Element, () => void>()
    vi.stubGlobal('ResizeObserver', class {
      constructor(private readonly hear: (entries: unknown[]) => void) {}
      observe(target: Element) {
        heard.set(target, () => this.hear([{ target, contentRect: target.getBoundingClientRect() }]))
      }
      unobserve() {}
      disconnect() {}
    })
    const it = await given({ panels: board('small', 'small'), arranging: true })
    const dashboard = it.one('dashboard')!
    standHigh(900)
    await it.press(it.pick(it.props.panels[0]!.id))
    heard.get(dashboard)!()
    const upright = dashboard.style.minHeight
    vi.spyOn(dashboard, 'clientWidth', 'get').mockReturnValue(844)
    heard.get(dashboard)!()
    expect([upright, dashboard.style.minHeight]).toEqual(['max(100%, 900px)', ''])
  })
})

it('gives the focus, as the panel whose tile has it goes, to the next tile, and at last to the page', async () => {
  const [one, two, three] = board('small', 'small', 'small')
  const it = await given({ panels: [one!, two!, three!] })
  it.tile(two!.id).querySelector('button')!.focus()
  const seen = [focus()]
  for (const panels of [[one!, three!], [one!], [] as ReturnType<typeof board>]) {
    it.props.panels = panels
    await nextTick()
    seen.push(focus())
  }
  expect(seen).toEqual([`tile-title of ${two!.id}`, `tile-title of ${three!.id}`, `tile-title of ${one!.id}`, 'dashboard'])
})
