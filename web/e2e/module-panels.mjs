// The end-to-end test of the panels of a service that is installed with the
// server, v0.4.0: the built App's dashboard, as dashboard-app.mjs has it, with a
// day in rows on it, against each server of servers.mjs, the stub and then the
// real server. The service and all that it gives are made up for the purpose: the
// stub joins its panels from its own state (stub-dashboard.mjs), and the real
// server follows it as the module that it is, in a process of its own. A journey
// runs on both but where JOURNEYS says why one cannot make it happen. They stand on
// a clock of the drive's own (noon.mjs), at a morning in London, by which the real
// server asks for the service's day too, and which a journey puts on while the App
// is open: the App hears of that at the next turn of its own clock, within 30
// seconds, and a journey waits for what comes of the turn. A change is told to an
// App by the real server, which then reads it with nothing pressed; over the stub,
// which tells of none, it is read as a share's window starts again.
//
// 1. A day with nothing in it, with two things, with six and with twelve, as a
//    tile of each size and opened: what each says, and its pictures; its sides on
//    a phone at 320 too, and in text of 200%, where the wall has one column.
// 2. One panel given each size in turn, from the bar, with a day in it, with
//    nothing, and while its service is down: what it says at each; hidden, and
//    shown again; and all of it as it was after a reload.
// 3. A thing that comes under way and ends as the clock goes, on a tile of each
//    size, with the first line of the wide one where it was.
// 4. A thing added, moved, done and removed while its panel is open, each heard
//    once, and two at once by how many; and on the page nothing.
// 5. Midnight, with the dashboard open, a day in one panel and nothing in another:
//    one read more, which has the new day; and where that fails that one and those
//    that are made of it again by themselves, and none by the turns of the clock.
// 6. Each reason for which a service's panel could not be read, on a tile of each
//    size and opened: with nothing to show, a Retry that fails and one that fills
//    it, and a service that was never reached; and with a day to show, that day
//    with its age and nothing under way, what to do, and the day after. On the stub
//    alone.
// 7. Icons that cannot be drawn, or that would run a script or fetch a file: the
//    mark stands, or the shape alone, nothing runs, and nothing is asked for. On
//    the stub alone.
// 8. The stub's dashboard held to the real server's, of what each says of the
//    service and of the order of every panel: a day in one panel and nothing in
//    another; for each reason that the service or one panel of it cannot be read;
//    as its panels are hidden, sized and put in order, with the service there and
//    down; the day after; as it has other panels, before it has begun again and
//    after; and of a service that was never reached, whose one tile leaves nothing of
//    what was chosen for it to the panels that take its place; and of one that was
//    never reached and has no key, which has no tile of its own.
// 9. On the real server alone, with a second page of the App open: a thing that is
//    added is on the tile of each, and one that is moved while the panel is open on
//    one of them is in it and on the other's tile, and is heard once, in that panel.
// 10. The same of a service that goes, by which the day stays and says how old it
//    is and why, and that is back, with the day as it is by then.
// 11. The same of a store that the service cannot use, which it tells nobody of: the
//    one page finds it as it reads the dashboard, and the other is told of it, once.
//    One panel says it and the one beside it does not; and then the store can be
//    used, as that panel is open.
// 12. On the real server alone, the server begun again while the service is down:
//    the panels stand in the user's order and size, with their icons, and say why
//    they are empty, and have their day once the service is there.
//
// How long after a change each page of the App had it is said, and not held.
//
// Each new state is measured and its picture kept as dashboard.mjs has them. A
// journey that draws nothing new runs once, on a phone in light. Run after
// `npm run build`, with PYTHON as servers.mjs says:
//
//   node e2e/module-panels.mjs [journey ...]
//
// runs the journeys that are named, or all of them.

import { DASHBOARD, DIALOG, MODES, PATH, SETTLED, appOver, arrangingOf, outOfReach, restarted, sleep, tileOf } from './dashboard-app.mjs'
import { fromNoon } from './noon.mjs'
import { NAMES } from './servers.mjs'

const setClock = fromNoon()
const { chrome, record, openedIn, journey, run } = await appOver('theophilus-module-panels', {
  readied: async (page) => {
    await setClock(page)
  },
})

// A time of the drive's days, in December 2026, when London keeps UTC; and as the
// service writes one, by a clock two hours ahead of that.
const DAY = 9
const at = (hour, minute = 0, day = DAY) => Date.UTC(2026, 11, day, hour, minute)
const written = (...when) => `${new Date(at(...when) + 2 * 3600000).toISOString().slice(0, 16)}+02:00`
const dateOf = (day) => `2026-12-${String(day).padStart(2, '0')}`
const MORNING = at(8, 16)
// How long the App may take to hear of a clock that was put on: a turn of its own,
// and a little more.
const A_TURN = 35000
// How long a journey waits for what the server finds by itself, in milliseconds. It
// looks again at the pace that ships (composition.py, AGAIN), and this is several
// times the longest wait of that, for a slow machine.
const PATIENCE = 180000

// What the service gives.
const drawn = (shapes) => `data:image/svg+xml;base64,${Buffer.from(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#000" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">${shapes}</svg>`).toString('base64')}`
const WAVES = drawn('<path d="M6 13a6 6 0 1 1 12 0"/><path d="M12 2.5V4"/><path d="M4.6 5.6l1.1 1.1"/><path d="M19.4 5.6l-1.1 1.1"/><path d="M2.5 17c1.6-1.6 3.2-1.6 4.75 0s3.2 1.6 4.75 0 3.2-1.6 4.75 0 3.2 1.6 4.75 0"/><path d="M6 21h12"/>')
const EMPTY = ['No tides today.', 'Tell {agent} where the boat is.']
const NOTHING = EMPTY.map((line) => line.replace('{agent}', NAMES.agent))
const almanac = (panels, more = {}) => ({ id: 'almanac', title: 'Almanac', panels, missed: null, ...more })
const panelOf = (id, title, size, given = {}) => ({ id, title, icon: WAVES, size, shown: true, rows: 3, empty: EMPTY, days: {}, fails: null, ...given })
const thing = (number, title, begins, ends, done) => ({ number, title, ...(begins && { time: typeof begins === 'string' ? begins : written(...begins) }), ...(ends && { until: typeof ends === 'string' ? ends : written(...ends) }), ...(done && { done }) })
const dayOf = (hours, untimed = [], day = DAY) => ({ days: { [dateOf(day)]: [{ kind: 'schedule', day: dateOf(day), total: hours.length + untimed.length, groups: [...(hours.length ? [{ items: hours }] : []), ...(untimed.length ? [{ title: 'No time set', items: untimed }] : [])] }] } })
const daysOf = (...days) => ({ days: Object.assign({}, ...days.map((each) => each.days)) })
const down = (reason, more = {}) => ({ failure: 'service_unavailable', reason, ...more })

const HOURS = [
  thing(1, 'Read the weather', [7], [7, 20], true), thing(2, 'High tide', [8], [8, 50]), thing(3, 'Harbour fair', [10, 0, 8], [18, 0, 10]), thing(4, 'Collect the spare key', [9, 30]),
  thing(5, 'Repair the pontoon', [11], [12, 30]), thing(6, 'Lunch on the quay', [13]), thing(7, 'Low tide', [14, 10]), thing(8, 'Night watch', [22], [2, 0, 10]),
]
const UNTIMED = [thing(9, 'Paint the rail'), thing(10, 'Order more rope', null, null, true), thing(11, 'Thank the pilot', dateOf(DAY)), thing(12, 'Mend the flag')]
const SIZES = ['small', 'wide', 'tall']
const DAYS = {
  none: {},
  two: dayOf([HOURS[3]], [UNTIMED[0]]),
  six: dayOf(HOURS.slice(0, 4), UNTIMED.slice(0, 2)),
  twelve: dayOf(HOURS, UNTIMED),
}

// A dashboard with these panels of the service alone, at a moment, over a
// conversation of one message; and, `changes`, one whose panels a journey changes,
// which has over the stub a share too, whose window starts again two minutes on.
// `before` is done to the server before the App is opened.
const window2 = (from) => ({ usage: { window: 604800, used: 0.24, resets_at: new Date(from + 120000).toISOString().replace(/\.\d+Z$/, '+00:00') }, servers: [] })
async function standing(server, mode, panels, walk, { from = MORNING, changes = false, before = async () => {} } = {}) {
  await setClock.to(from)
  const byShare = changes && server.scripted
  const begun = { service: almanac(panels), messages: [{ id: 'm1', sender: 'user', text: 'When is the next high tide?', time: new Date(from - 3600000).toISOString() }] }
  await journey([server, mode, begun, async (served) => {
    await served.clock(from)
    for (const id of ['queue', 'memory', 'context', 'subagents', 'files']) await served.shows(id, false)
    await served.shows('usage', byShare)
    if (byShare) await served.ran(window2(from))
    await before(served)
  }], async (app) => {
    const { page, served } = app
    await app.dashboard()
    if (panels.length) await page.waitForSelector(tileOf(`almanac.${panels[0].id}`))
    await page.waitForFunction((view) => !document.querySelector(`${view} [data-testid=tile-loading]`), {}, DASHBOARD)
    // Puts the server's clock to a moment, then Node's and the page's.
    const goesTo = async (moment) => {
      await served.clock(moment)
      await setClock.to(moment, page)
    }
    await walk({
      ...app,
      ...sayingOf(app),
      it: arrangingOf(app, server, mode),
      goesTo,
      // Has what the service gives now read by the App: told of it, over the real
      // server; and over the stub as the share's window starts again, past which
      // the clock is put.
      async rereads(offered) {
        const read = page.waitForResponse((response) => new URL(response.url()).pathname === PATH, { timeout: A_TURN })
        await served.offers(offered)
        if (byShare) {
          const passed = Date.now() + 121000
          await served.ran(window2(passed))
          await goesTo(passed)
        }
        await read
        await sleep(SETTLED)
      },
    })
  })
}
// What an App's tiles and its opened panel say.
const sayingOf = ({ page }) => ({
  says: (id) => page.$eval(tileOf(id), saidOf),
  opens: () => page.$eval(DIALOG, openedOf),
  heard: (id) => page.$eval(`${tileOf(id)} [data-testid=tile-title]`, (title) => title.getAttribute('aria-label').replace(/[\u2068\u2069]/g, '')),
})
// Waits until `is` gives true, for so many milliseconds at the most.
async function until(is, within) {
  const from = performance.now()
  while (!(await is())) {
    if (performance.now() - from > within) throw new Error(`not in ${within} ms: ${is}`)
    await sleep(100)
  }
}

// Runs in the page, on a tile: what it says under its head, as it is drawn. Its
// rows, each in one line, and the row under them; or what leads it, a part at a
// time, less any that has no room there.
function saidOf(tile) {
  const wordsOf = (part) => part.innerText.replace(/[\u2068\u2069]/g, '').replace(/\s+/g, ' ').trim()
  const rows = tile.querySelector('[data-testid=tile-rows]')
  if (rows) return [...rows.querySelectorAll('li, [data-slot=block-more]')].map((row) => (row.localName === 'button' ? wordsOf(row) : [...row.querySelectorAll('[data-slot=block-when], [data-slot=block-what], [data-slot=badge], svg')].map((part) => (part.localName === 'svg' ? '✓' : wordsOf(part))).join(' ')))
  const room = tile.querySelector('[data-testid=tile-lead]')
  const box = room.getBoundingClientRect()
  return [...room.children].filter((part) => part.getBoundingClientRect().left < box.right - 1).flatMap((part) => (part.dataset.testid === 'tile-after' ? [wordsOf(part.firstElementChild), wordsOf(part.lastElementChild)] : wordsOf(part)))
}
// And on an opened panel: what stands under its title, each thing of a day in one
// line, with what is over it and under it.
function openedOf(dialog) {
  const wordsOf = (part) => part.innerText.replace(/[\u2068\u2069]/g, '').replace(/\s+/g, ' ').trim()
  return [...dialog.querySelectorAll('[data-testid=panel-why], [data-testid=panel-advice], [data-testid=panel-says] > p, [data-testid=panel-nothing], h3, h4, li, [data-slot=block-rest]')].map((part) => (part.localName === 'li' ? [...part.querySelectorAll('[data-slot=block-when], [data-slot=block-what], [data-slot=badge], svg')].map((each) => (each.localName === 'svg' ? '✓' : wordsOf(each))).join(' ') : wordsOf(part)))
}

// What each day says on a tile of each size, and opened.
const SAYS = {
  none: { small: [...NOTHING], wide: [...NOTHING], tall: [...NOTHING], opened: [...NOTHING] },
  two: {
    small: ['09:30', 'Collect the spare key', '1 more'], wide: ['09:30 Collect the spare key', 'Today Paint the rail'], tall: ['09:30', 'Collect the spare key', '1 more', 'No time set', 'Paint the rail'],
    opened: ['Today, Wednesday 9 December', '09:30 Collect the spare key', 'No time set', 'Paint the rail'],
  },
  six: {
    small: ['Now', 'High tide', 'Until 08:50 · 3 more'], wide: ['07:00 Read the weather ✓', '08:00 High tide Now', '8 Dec Harbour fair Now', '09:30 Collect the spare key', 'Today Paint the rail', 'Today Order more rope ✓'], tall: ['Now', 'High tide', 'Until 08:50 · 3 more', '8 Dec', 'Harbour fair', '09:30', 'Collect the spare key', 'No time set', 'Paint the rail'],
    opened: ['Today, Wednesday 9 December', '07:00 07:20 Read the weather ✓', '08:00 08:50 High tide Now', '8 Dec 10 Dec Harbour fair Now', '09:30 Collect the spare key', 'No time set', 'Paint the rail', 'Order more rope ✓'],
  },
  twelve: {
    small: ['Now', 'High tide', 'Until 08:50 · 9 more'], wide: ['08:00 High tide Now', '8 Dec Harbour fair Now', '09:30 Collect the spare key', '11:00 Repair the pontoon', '13:00 Lunch on the quay', '5 more items · 2 done'], tall: ['Now', 'High tide', 'Until 08:50 · 9 more', '8 Dec', 'Harbour fair', '09:30', 'Collect the spare key', '11:00', 'Repair the pontoon'],
    opened: ['Today, Wednesday 9 December', '07:00 07:20 Read the weather ✓', '08:00 08:50 High tide Now', '8 Dec 10 Dec Harbour fair Now', '09:30 Collect the spare key', '11:00 12:30 Repair the pontoon', '13:00 Lunch on the quay', '14:10 Low tide', '22:00 10 Dec Night watch', 'No time set', 'Paint the rail', 'Order more rope ✓', 'Thank the pilot', 'Mend the flag'],
  },
}

// 1. Each day on a tile of each size, and opened.
async function eachDay(server, mode) {
  const panels = Object.entries(DAYS).flatMap(([many, given]) => ['wide', 'small', 'tall'].map((size) => panelOf(`${many}-${size}`, `Tides, ${many}`, size, given)))
  await standing(server, mode, panels, async ({ page, looks, holds, says, opens, opened, closed, heard }) => {
    for (const many of Object.keys(DAYS)) {
      const found = Object.fromEntries(await Promise.all(SIZES.map(async (size) => [size, await says(`almanac.${many}-${size}`)])))
      const { opened: _, ...meant } = SAYS[many]
      await holds(`a day of ${many} says on a tile of each size what is under way or next, by the clock, and what there is room for of the rest`, found, meant)
    }
    const names = await Promise.all(['two-wide', 'twelve-wide', 'twelve-small', 'none-tall'].map((each) => heard(`almanac.${each}`)))
    await holds('and is heard by how many are left and done where its rows are, and else by what leads it', names, ['Tides, two: 2 left.', 'Tides, twelve: 10 left, 2 done.', 'Tides, twelve: High tide, now, until 08:50. 9 more.', `Tides, none: ${NOTHING.join(' ')}`])
    await looks('a day on a tile of each size')
    for (const many of Object.keys(DAYS)) {
      await opened(`almanac.${many}-small`)
      await holds(`a day of ${many}, opened, is whole, under the name of the day, each group by its title, or its own words where it holds nothing`, await opens(), SAYS[many].opened)
      await looks(`a day of ${many}, opened`)
      await closed()
    }
    if (mode.size !== 'phone') return
    // The narrowest there is, and the largest text, in which the wall has one
    // column and a wide tile half as many lines, each of two.
    const large = (size) => page.evaluate((size) => void (document.documentElement.style.fontSize = size), size)
    for (const [width, text] of [[320, ''], [390, '200%'], [320, '200%']]) {
      await page.setViewport({ ...mode.viewport, width })
      await large(text)
      await sleep(SETTLED)
      const where = `at ${width}${text && ', in text of 200%'}`
      if (text) await holds(`${where}, a wide tile has half as many lines, when each is over what it is`, [await says('almanac.twelve-wide'), await page.$$eval(`${tileOf('almanac.twelve-wide')} li`, (rows) => rows.every((row) => row.children[1].getBoundingClientRect().bottom <= row.children[2].getBoundingClientRect().top + 1))], [['08:00 High tide Now', '8 Dec Harbour fair Now', '8 more items · 2 done'], true])
      await looks(`a day on a tile of each size, ${where}`)
      await opened('almanac.twelve-tall')
      await looks(`a day of twelve, opened, ${where}`)
      await closed()
    }
    await large('')
  })
}

// 2. One panel given each size in turn, hidden and shown again.
async function eachSize(server) {
  const ID = 'almanac.tides'
  for (const [what, given, meant, missed = null] of [
    ['with a day in it', DAYS.twelve, SAYS.twelve],
    ['with nothing in it', {}, SAYS.none],
    ['while its service is down', DAYS.twelve, Object.fromEntries(SIZES.map((size) => [size, ['Could not load.', 'Almanac is not responding.']])), 'no_answer'],
  ]) {
    await standing(server, MODES[0], [panelOf('tides', 'Tides', 'wide', given)], async ({ holds, comes, says, it }) => {
      const seen = {}
      await it.turn()
      await it.pick(ID)
      for (const size of ['small', 'tall', 'wide']) {
        await it.act(size)
        await it.settled()
        seen[size] = [await says(ID), await it.sizeOf(ID)]
      }
      await holds(`one panel ${what}, given each size from the bar, says at each what a tile of that size does`, seen, Object.fromEntries(['small', 'tall', 'wide'].map((size) => [size, [meant[size], size]])))
      await it.act('tall')
      await it.settled()
      await it.act('hide')
      await it.settled()
      const away = await it.stands()
      await it.show(ID)
      await it.settled()
      await comes(`and hidden it is not there, and shown again it has its size and all it holds, ${what}`, async () => [away, await says(ID).catch(() => null), await it.sizeOf(ID)], [[], meant.tall, 'tall'])
      await it.turn()
      await it.reload()
      await comes(`and is the same after a reload, ${what}`, async () => [await says(ID).catch(() => null), await it.sizeOf(ID)], [meant.tall, 'tall'])
    }, { before: (served) => served.serviceMissed(missed) })
  }
}

// 3. What the clock alone changes.
async function asTheClockGoes(server) {
  const panels = ['wide', 'small', 'tall'].map((size) => panelOf(size, `Tides, ${size}`, size, dayOf([HOURS[1], ...HOURS.slice(3)], UNTIMED)))
  await standing(server, MODES[0], panels, async ({ goesTo, holds, comes, says, reads }) => {
    const all = async () => [(await says('almanac.wide')).slice(0, 2), (await says('almanac.small')), (await says('almanac.tall')).slice(0, 5)]
    const begun = reads()
    await holds('before a thing is under way each tile has it by its hour', await all(), [['08:00 High tide', '09:30 Collect the spare key'], ['08:00', 'High tide', '8 more'], ['08:00', 'High tide', '8 more', '09:30', 'Collect the spare key']])
    await goesTo(at(8))
    await comes('as its time comes it is under way, until its end, on a tile of each size', all, [['08:00 High tide Now', '09:30 Collect the spare key'], ['Now', 'High tide', 'Until 08:50 · 8 more'], ['Now', 'High tide', 'Until 08:50 · 8 more', '09:30', 'Collect the spare key']], A_TURN)
    await goesTo(at(8, 50))
    await comes('and as that comes it is under way no more, and gives way to the next where one leads, while the first line of the wide tile stays where it was', all, [['08:00 High tide', '09:30 Collect the spare key'], ['09:30', 'Collect the spare key', '8 more'], ['09:30', 'Collect the spare key', '8 more', '11:00', 'Repair the pontoon']], A_TURN)
    await holds('all of it with no read of the dashboard', reads() - begun, 0)
  }, { from: at(7, 58) })
}

// What a journey changes in a day, and every line that a page's status lines say
// from when it is listened to, in the order they are said.
const [, HIGH, , KEY, PONTOON] = HOURS
const TOW = thing(20, 'Tow the dinghy', [10, 15])
const MOVED = { ...TOW, time: written(12, 45) }
const listens = (page) => page.evaluate(() => {
  window.__said = []
  new MutationObserver((changes) => {
    for (const { target } of changes) {
      const line = (target.nodeType === Node.TEXT_NODE ? target.parentElement : target)?.closest('[role=status], [aria-live]')
      const words = line?.textContent.replace(/[\u2068\u2069]/g, '').trim()
      if (words) window.__said.push(words)
    }
  }).observe(document.body, { childList: true, characterData: true, subtree: true })
})
const heardSince = (page) => page.evaluate(() => window.__said.splice(0))

// 4. What changes while a panel is open, as it is heard.
async function whileItIsOpen(server) {
  const panel = (hours) => [panelOf('tides', 'Tides', 'wide', dayOf(hours))]
  await standing(server, MODES[0], panel([HIGH, KEY, PONTOON]), async ({ page, holds, opens, opened, closed, rereads, says }) => {
    await listens(page)
    await opened('almanac.tides')
    await heardSince(page)
    const said = []
    for (const hours of [[HIGH, KEY, TOW, PONTOON], [HIGH, KEY, PONTOON, MOVED], [HIGH, KEY, PONTOON, { ...MOVED, done: true }], [HIGH, KEY, PONTOON], [HIGH, KEY, PONTOON], [{ ...HIGH, done: true }, PONTOON]]) {
      await rereads(panel(hours))
      said.push(await heardSince(page))
    }
    await holds('while its panel is open, a thing that is added, moved, done and removed is heard once each, by its name, one that is as it was not at all, and two at once by how many', said, [['Added: Tow the dinghy, 10:15.'], ['Changed: Tow the dinghy, 12:45.'], ['Done: Tow the dinghy.'], ['Removed: Tow the dinghy.'], [], ['2 items changed.']])
    await holds('and is drawn', (await opens()).slice(1), ['08:00 08:50 High tide ✓', '11:00 12:30 Repair the pontoon'])
    await closed()
    await heardSince(page)
    await rereads(panel([HIGH, KEY, TOW, PONTOON]))
    await holds('on the page the same is drawn, and heard not at all', [await says('almanac.tides'), await heardSince(page)], [['08:00 High tide Now', '09:30 Collect the spare key', '10:15 Tow the dinghy', '11:00 Repair the pontoon'], []])
  }, { changes: true })
}

// 5. A new day, with the dashboard open.
async function atMidnight(server) {
  const next = DAY + 1
  const panels = [
    panelOf('tides', 'Tides', 'wide', daysOf(DAYS.two, dayOf([thing(1, 'High tide', [8, 40, next])], [], next))),
    panelOf('sails', 'Sails', 'small', dayOf([thing(2, 'Dry the sails', [9, 0, next])], [], next)),
  ]
  await standing(server, MODES[0], panels, async ({ page, goesTo, says, comes, holds, heard, reads }) => {
    const both = async () => [await says('almanac.tides'), await says('almanac.sails')]
    await holds('late in the evening a day and an empty one say what they hold', await both(), [['09:30 Collect the spare key', 'Today Paint the rail'], NOTHING])
    const before = reads()
    await goesTo(at(0, 0, next) + 5000)
    await comes('at midnight the new day is there, of both', both, [['08:40 High tide'], ['09:00', 'Dry the sails']], A_TURN)
    await holds('by one read of the dashboard more', reads() - before, 1)
    // The next midnight, with a server that does not answer.
    await goesTo(at(23, 59, next))
    const back = await outOfReach(page)
    const then = reads()
    await goesTo(at(0, 0, next + 1) + 5000)
    await until(() => reads() > then, A_TURN)
    const WHY = 'The server is not responding.'
    await comes('where that fails each tile says that it could not refresh, and is heard to say why, which the page says once for all of them, and nothing of the day that has ended', async () => [await both(), (await heard('almanac.tides')).includes(WHY)], [[['Could not refresh.'], ['Could not refresh.']], true])
    // Two turns of the App's clock, at each of which it could ask again.
    await sleep(2 * A_TURN)
    // A read that fails is made again six times in the first 61 seconds, and after
    // that not for a minute (src/lib/waits.ts).
    await holds('and it is asked for once, and again by the six tries of a read that fails, however often the clock turns then', reads() - then, 7)
    await back()
  }, { from: at(23, 58) })
}

// 6. Why a service's panel could not be read.
const REINSTALL = 'If this continues, reinstall Theophilus. Your data is kept.'
const LOCKED = 'The file that holds the tides is locked by another program. Close that program.'
const REASONS = {
  no_answer: ['Almanac is not responding.', REINSTALL],
  key_missing: ['The key for Almanac is missing.', REINSTALL],
  key_refused: ['Almanac refused the key from Theophilus.', REINSTALL],
  not_understood: ['The response from Almanac could not be read.', REINSTALL],
  store_unavailable: ['Almanac cannot use its data.', LOCKED],
}
// What a tile of each size says of the day of twelve that could not be read again:
// of nothing in it that it is under way. On a phone its age has a line of its own
// on a tall tile, which has room for one thing fewer.
const isOld = (lines) => lines.map((line) => line.replace(/ Now$/, ''))
const keptOf = ({ size }) => ({ small: ['08:00', 'High tide', '9 more'], wide: isOld(SAYS.twelve.wide), tall: ['08:00', 'High tide', '9 more', '8 Dec', 'Harbour fair', '09:30', 'Collect the spare key', ...(size === 'phone' ? [] : ['11:00', 'Repair the pontoon'])] })
async function eachReason(server, mode) {
  const why = (reason) => ({ fails: down(reason, reason === 'store_unavailable' ? { why: LOCKED } : {}) })
  const panels = (given) => Object.keys(REASONS).flatMap((reason, index) => ['wide', 'small', 'tall'].map((size) => panelOf(`${reason}-${size}`, `Tides ${index + 1}`, size, given(reason))))
  // Beside it a service of its title that was never reached.
  const never = almanac([], { id: 'quays', missed: 'no_answer', listed: null })
  await standing(server, mode, panels(why), async ({ page, served, looks, holds, comes, says, opens, opened, closed, dashboard, back, press, age, goesTo }) => {
    const onEach = async () => Object.fromEntries(await Promise.all(Object.keys(REASONS).map(async (reason) => [reason, await Promise.all(SIZES.map((size) => says(`almanac.${reason}-${size}`)))])))
    const all = (saying) => Object.fromEntries(Object.entries(REASONS).map(([reason, [because]]) => [reason, SIZES.map(() => [saying, because])]))
    await holds('with nothing to show, a tile of each size says that it could not load, and why, for each reason, and so does the one of a service that was never reached', [await onEach(), await says('module:quays')], [all('Could not load.'), ['Could not load.', 'Almanac is not responding.']])
    await looks('a service that could not be read, with nothing to show')
    const told = {}
    for (const reason of Object.keys(REASONS)) {
      await opened(`almanac.${reason}-small`)
      told[reason] = await opens()
      if (reason === 'store_unavailable') await looks('a service that cannot use its data, opened')
      await closed()
    }
    await holds('and opened each says why, and at once what to do, which of its data is what the service itself says', told, REASONS)
    // Asked for again, for nothing; and then for something.
    await opened('almanac.no_answer-wide')
    await press(`${DIALOG} [data-testid=panel-refresh]`)
    await comes('a Retry that fails says why once more, and what to do', () => page.$eval(DIALOG, (dialog) => [dialog.querySelector('[role=status]').textContent.replace(/[\u2068\u2069]/g, ''), dialog.querySelector('[data-testid=panel-advice]')?.textContent]), REASONS.no_answer)
    await served.offers(panels(() => DAYS.two))
    await press(`${DIALOG} [data-testid=panel-refresh]`)
    await comes('and one that is answered fills it, with neither', opens, SAYS.two.opened)
    await closed()

    // With a day to show: read, and then read again for nothing, twenty minutes on.
    await back()
    await served.offers(panels(() => DAYS.twelve))
    await dashboard()
    await comes('once it is there again each has its day', () => says('almanac.no_answer-small'), SAYS.twelve.small)
    await back()
    await served.offers(panels(why))
    await goesTo(MORNING + 1200000)
    await dashboard()
    const kept = keptOf(mode)
    await comes('with a day to show, it stays on a tile of each size, for each reason, with nothing said to be under way', onEach, Object.fromEntries(Object.keys(REASONS).map((reason) => [reason, SIZES.map((size) => kept[size])])))
    await comes('and says how old it is', () => Promise.all(SIZES.map((size) => age(`almanac.key_refused-${size}`))), ['20m ago', '20m ago', '20m ago'], A_TURN)
    await looks('a service that could not be read again, with a day to show')
    const shown = {}
    for (const reason of Object.keys(REASONS)) {
      await opened(`almanac.${reason}-small`)
      shown[reason] = (await opens()).slice(0, reason === 'no_answer' ? 2 : 3)
      if (reason === 'key_refused') await looks('a service that refused the key, opened, with a day to show')
      if (reason === 'no_answer') {
        await press(`${DIALOG} [data-testid=panel-refresh]`)
        await comes('where nothing answered, what to do is said once a Retry has failed', async () => (await opens()).slice(0, 3), [`${REASONS.no_answer[0]} As of today at 08:16`, REINSTALL, 'Today, Wednesday 9 December'])
      }
      await closed()
    }
    await holds('and opened each says why, how old it is and, where asking again gets the same, what to do, over that day', shown, Object.fromEntries(Object.entries(REASONS).map(([reason, [because, advice]]) => [reason, [`${because} As of today at 08:16`, ...(reason === 'no_answer' ? [] : [advice]), 'Today, Wednesday 9 December']])))

    // The day after.
    await goesTo(MORNING + 86400000)
    // Why is there whole, or not at all: a phone's small tile has no room for the
    // longest, of three lines, under a head that has its age.
    const after = all('Could not refresh.')
    if (mode.size === 'phone') after.not_understood[0] = after.not_understood[0].slice(0, 1)
    await comes('the day after, no tile shows any of it, and each says that it could not refresh, and why, where that has room', onEach, after, A_TURN)
    await looks('a service that could not be read again, the day after')
    await opened('almanac.no_answer-tall')
    await holds('and opened it has that day, under its own date, with how old it is', (await opens()).filter((_, index) => index < 3), [`${REASONS.no_answer[0]} As of yesterday at 08:16`, 'Yesterday, Wednesday 9 December', '07:00 07:20 Read the weather ✓'])
    await looks('a service that could not be read again, opened the day after')
    await closed()
  }, { before: ({ stub }) => stub.state.services.push(never) })
}

// 7. Icons that a service should not have given.
async function strangeIcons(server) {
  const SEEN = '/seen-by-an-icon'
  const icons = {
    waves: WAVES,
    'no drawing': `data:image/svg+xml;base64,${Buffer.from('No drawing at all.').toString('base64')}`,
    script: drawn(`<path d="M3 12h18"/><script>parent.__ran = true; fetch('${SEEN}')</script>`),
    onload: drawn(`<path d="M3 12h18"/><g onload="top.__ran = true"/>`),
    fetch: drawn(`<path d="M3 12h18"/><image href="${SEEN}.png" width="9" height="9"/><style>@import url(${SEEN}.css); path { fill: url(${SEEN}.svg#a) }</style>`),
    address: `${SEEN}.svg`,
    'end of a style': `${WAVES}); background-image: url(${SEEN}.png`,
  }
  const panels = Object.entries(icons).map(([what, icon], index) => panelOf(`icon-${index}`, what, 'small', { icon }))
  const asked = []
  await standing(server, MODES[0], [], async ({ page, served, holds, back, dashboard, looks }) => {
    page.on('request', (request) => asked.push(request.url()))
    await back()
    await served.offers(panels)
    // They are there once the service has begun again.
    await served.serviceMissed('no_answer')
    await served.serviceMissed(null)
    await dashboard()
    await page.waitForSelector(tileOf('almanac.icon-0'))
    await sleep(SETTLED)
    const marks = await page.$$eval(`${DASHBOARD} [data-testid=dashboard-tile]`, (tiles) => Object.fromEntries(tiles.map((tile) => [tile.querySelector('[data-testid=tile-title]').textContent.trim(), tile.querySelector('[data-testid=panel-mark]').dataset.mark])))
    await holds('an icon that is a drawing stands in its mark\'s place, whatever else is in its file, and the mark stands where it is no drawing or another address', marks, { waves: 'icon', 'no drawing': 'tool', script: 'icon', onload: 'icon', fetch: 'icon', address: 'tool', 'end of a style': 'tool' })
    const strange = asked.filter((url) => url.includes(SEEN) || !(url.startsWith(served.url) || url.startsWith('data:')))
    await holds('and nothing in one runs, or is asked of anybody', [await page.evaluate(() => window.__ran ?? null), strange, await page.$$eval(`${DASHBOARD} [data-testid=panel-mark] :is(script, image, style)`, (found) => found.length)], [null, [], 0])
    await looks('icons of a service')
  })
}

// 8. The stub's answer held to the real server's.
const ANSWERS = []
async function alike(server) {
  await setClock.to(MORNING)
  const panels = [
    panelOf('tides', 'Tides', 'wide', daysOf(DAYS.twelve, dayOf([thing(1, 'High tide', [8, 40, DAY + 1])], [], DAY + 1))),
    panelOf('sails', 'Sails', 'small'),
    panelOf('moon', 'Moon', 'tall', { ...DAYS.two, shown: false, icon: null }),
  ]
  const TIDES = 'almanac.tides'
  const NEVER = 'module:almanac'
  const answers = {}
  // What the server answers of the service, and in what order every panel stands,
  // once the panel `id` is there and could be read, or not for the reason that is
  // `meant`, since the real one finds some of that by itself; and whatever it answers
  // where that does not come.
  const answered = async (served, what, id, meant = null) => {
    let found
    for (const from = performance.now(); performance.now() - from < PATIENCE; await sleep(100)) {
      found = (await (await fetch(`${served.url}${PATH}`)).json()).panels
      const panel = found.find((each) => each.id === id)
      if (panel && (panel.reason ?? panel.failure) === meant) break
    }
    return (answers[what] = [found.map((panel) => panel.id), found.filter((panel) => panel.tool === NEVER)])
  }
  const over = async (service, walk) => {
    const served = await server.begin({ service })
    try {
      await served.clock(MORNING)
      await walk(served)
    } finally {
      await served.end()
    }
  }

  await over(almanac(panels), async (served) => {
    await answered(served, 'a day in one, nothing in another, and one that ships hidden and with no icon', TIDES)
    await served.offers([{ ...panels[0], ...DAYS.six }, { ...panels[1], ...DAYS.two }, panels[2]])
    await answered(served, 'another day in each', TIDES)
    await served.offers(panels)
    for (const reason of ['no_answer', 'key_missing', 'key_refused', 'not_understood']) {
      await served.serviceMissed(reason)
      await answered(served, `missed, ${reason}`, TIDES, reason)
    }
    await served.serviceMissed(null)
    await answered(served, 'and there again', TIDES)
    await served.panelFails('tides', down('store_unavailable', { why: LOCKED }))
    await answered(served, 'one whose store is locked', TIDES, 'store_unavailable')
    await served.panelFails('tides', { failure: 'failed' })
    await answered(served, 'one that met a fault', TIDES, 'failed')
    await served.shows(TIDES, false)
    await answered(served, 'that one hidden', TIDES)
    await served.shows('almanac.moon', true)
    await served.resizes(TIDES, 'tall')
    await served.resizes('almanac.sails', 'wide')
    await served.arranges(['almanac.sails', 'usage', TIDES])
    await answered(served, 'one shown, two of another size, and all in another order', TIDES)
    await served.serviceMissed('no_answer')
    await served.shows(TIDES, true)
    await answered(served, 'the same with the service down', TIDES, 'no_answer')
    await served.serviceMissed(null)
    await served.panelFails('tides', null)
    await answered(served, 'and with it back', TIDES)
    await setClock.to(MORNING + 86400000)
    await served.clock(MORNING + 86400000)
    await answered(served, 'the day after', TIDES)
    await setClock.to(MORNING)
  })
  await over(almanac(panels), async (served) => {
    await served.offers([{ ...panels[0], ...DAYS.two, title: 'High water', size: 'small' }, panelOf('stars', 'Stars', 'wide', DAYS.two)])
    await answered(served, 'other panels of it, while it goes on: one of another title and size, one gone and one new', TIDES)
    await served.serviceMissed('key_missing')
    await answered(served, 'other panels of it, without its key', TIDES, 'key_missing')
    await served.serviceMissed(null)
    await answered(served, 'other panels of it, with its key put back', TIDES)
    await served.serviceMissed('no_answer')
    await answered(served, 'other panels of it, while it is down', TIDES, 'no_answer')
    await served.serviceMissed(null)
    await answered(served, 'other panels of it, once it has begun again', 'almanac.stars')
  })
  await over(almanac(panels, { missed: 'no_answer' }), async (served) => {
    const [ships] = await answered(served, 'never reached', NEVER, 'no_answer')
    await served.resizes(NEVER, 'tall')
    await served.arranges([NEVER, 'files'])
    await answered(served, 'never reached, tall and first', NEVER, 'no_answer')
    await served.shows(NEVER, false)
    await answered(served, 'never reached, and hidden', NEVER)
    await served.serviceMissed(null)
    const [ids, [tides]] = await answered(served, 'reached at last', TIDES)
    record(`${server.name}: what was chosen for the tile of a service that was never reached is of none of its panels, once they are there in its place`, tides.size === 'wide' && tides.shown && ids[0] === 'files' && ids.indexOf(TIDES) === ships.indexOf(NEVER) && !ids.includes(NEVER), JSON.stringify([ids, tides.size, tides.shown]))
  })
  await over(almanac(panels, { missed: 'key_missing' }), async (served) => {
    await answered(served, 'never reached, and without a key', NEVER)
    await served.shows(NEVER, true)
    await answered(served, 'never reached, without a key, and its tool shown', NEVER)
    await served.serviceMissed(null)
    await answered(served, 'reached at last, by its key', TIDES)
  })
  ANSWERS.push(answers)
  if (ANSWERS.length < 2) return
  const [stub, real] = ANSWERS.map((each) => Object.entries(each).map(([what, answer]) => [what, JSON.stringify(answer)]))
  for (const [index, [what, answer]] of real.entries()) record(`the stub says of a service what the server says: ${what}`, stub[index][1] === answer, `${stub[index][1]} | ${answer}`)
}

// ----- With the server that follows the service.

// The dashboard on a second device too, while `walk` is taken. Both are marked, so
// that a reload of either is seen.
async function onTwo(app, server, mode, walk) {
  const context = await chrome.browser.createBrowserContext()
  try {
    const other = await openedIn(context, app.served, server, mode)
    await other.dashboard()
    for (const { page } of [app, other]) await page.evaluate(() => (window.__same = true))
    await walk({ ...other, ...sayingOf(other) })
  } finally {
    await context.close()
  }
}
// Holds that each device comes to say what is meant of it, with nothing pressed and
// no reload, each given with what reads that of it; and says how long after now each
// did, which is no matter of what is held.
async function reaches(what, ...devices) {
  const from = performance.now()
  const took = await Promise.all(devices.map(async ([device, read, meant], index) => {
    await device.comes(`${what}${index ? ', on a second device' : ''}`, async () => [await read(device).catch(() => null), await device.page.evaluate(() => window.__same === true)], [meant, true], PATIENCE)
    return Math.round(performance.now() - from)
  }))
  console.log(`${devices[0][0].where}: ${what}: ${took.join(' ms, and on a second device ')} ms after`)
}
const SIZED = ['wide', 'small', 'tall'].map((size) => panelOf(size, `Tides, ${size}`, size, DAYS.twelve))
const onEachSize = async ({ says }) => Object.fromEntries(await Promise.all(SIZES.map(async (size) => [size, await says(`almanac.${size}`)])))
const { opened: _, ...TWELVE } = SAYS.twelve
const AS_OF = 'As of today at 08:16'
const TODAY = 'Today, Wednesday 9 December'

// 9. A change, followed.
async function follows(server, mode) {
  const panels = (hours) => [panelOf('tides', 'Tides', 'wide', dayOf(hours)), panelOf('sails', 'Sails', 'small', dayOf([PONTOON]))]
  await standing(server, mode, panels([HIGH, KEY, PONTOON]), (app) => onTwo(app, server, mode, async (other) => {
    const { page, served, holds, opens, opened, rereads, looks } = app
    await served.offers(panels([HIGH, KEY, TOW, PONTOON]))
    const added = [({ says }) => says('almanac.tides'), ['08:00 High tide Now', '09:30 Collect the spare key', '10:15 Tow the dinghy', '11:00 Repair the pontoon']]
    await reaches('a thing that the agent adds is on the tile', [app, ...added], [other, ...added])
    await looks('a day that followed a change')
    await opened('almanac.tides')
    for (const each of [app, other]) await listens(each.page)
    await served.offers(panels([HIGH, KEY, PONTOON, MOVED]))
    const MOVES = '12:45 Tow the dinghy'
    await reaches('one that it moves while the panel is open here is in that panel, and on the tile of the other', [app, async () => (await opens()).at(-1), MOVES], [other, async ({ says }) => (await says('almanac.tides')).at(-1), MOVES])
    // The same day once more, which is read again and says nothing.
    await rereads(panels([HIGH, KEY, PONTOON, MOVED]))
    await holds('it is spoken once, in the open panel, and on the page not at all', [await heardSince(page), await heardSince(other.page)], [['Changed: Tow the dinghy, 12:45.'], []])
    await looks('a day that followed a change, opened')
  }))
}

// 10. The service gone, and back.
async function goneAndBack(server, mode) {
  await standing(server, mode, SIZED, (app) => onTwo(app, server, mode, async (other) => {
    const { served, holds, opens, opened, closed, looks, age } = app
    await holds('a day stands on a tile of each size', await onEachSize(app), TWELVE)
    await served.serviceMissed('no_answer')
    await reaches('as the service goes the day stays on a tile of each size, with nothing said to be under way', [app, onEachSize, keptOf(mode)], [other, onEachSize, keptOf(mode)])
    await holds('and says how old it is', (await Promise.all(SIZES.map((size) => age(`almanac.${size}`)))).every(Boolean), true)
    await looks('a service that went while the page was open')
    await opened('almanac.tall')
    await holds('and opened it says why, and how old it is', (await opens()).slice(0, 2), [`${REASONS.no_answer[0]} ${AS_OF}`, TODAY])
    await looks('a service that went while the page was open, opened')
    await closed()
    // What has changed by the time that it is back is told by nobody.
    await served.offers(SIZED.map((panel) => ({ ...panel, ...DAYS.two })))
    await served.serviceMissed(null)
    const { opened: _, ...two } = SAYS.two
    await reaches('and once it is back each has the day as it is by then', [app, onEachSize, two], [other, onEachSize, two])
    await holds('with no age', await Promise.all(SIZES.map((size) => age(`almanac.${size}`))), [null, null, null])
  }))
}

// 11. A store that is lost, and found.
async function storeLost(server, mode) {
  const panels = [panelOf('tides', 'Tides', 'wide', DAYS.twelve), panelOf('sails', 'Sails', 'small', dayOf([PONTOON]))]
  const both = async ({ says }) => [await says('almanac.tides'), await says('almanac.sails')]
  const SAILS = ['11:00', 'Repair the pontoon']
  await standing(server, mode, panels, (app) => onTwo(app, server, mode, async (other) => {
    const { served, back, dashboard, holds, opens, opened, looks } = app
    // The service tells nobody of it, so it is found as a device next reads the
    // dashboard; and each other hears of it from the server, a second later, since
    // the service answers at once that it cannot.
    await back()
    await served.panelFails('tides', down('store_unavailable', { why: LOCKED }))
    const before = other.reads()
    await dashboard()
    const LOST = [both, [keptOf(mode).wide, SAILS]]
    await reaches('where its store cannot be used the day stays on the tile, with nothing said to be under way, and the panel beside it is as it was', [app, ...LOST], [other, ...LOST])
    // Past the server's next try, which finds the same.
    await sleep(3000)
    await holds('of which the other device was told once', other.reads() - before, 1)
    await opened('almanac.tides')
    await holds('and opened it says why, how old it is and, in the service\'s own words, what to do', (await opens()).slice(0, 3), [`${REASONS.store_unavailable[0]} ${AS_OF}`, LOCKED, TODAY])
    await looks('a store that cannot be used, opened over the day')
    await served.panelFails('tides', null)
    await reaches('and once it can the panel that is open has the day again, and says neither, and so has the tile of the other', [app, opens, SAYS.twelve.opened], [other, both, [TWELVE.wide, SAILS]])
  }))
}

// 12. Theophilus begun again while the service is down.
async function begunAgain(server, mode) {
  const ID = 'almanac.tides'
  await standing(server, mode, [panelOf('sails', 'Sails', 'small', dayOf([PONTOON])), panelOf('tides', 'Tides', 'wide', DAYS.twelve)], async (app) => {
    const { page, served, it, comes, holds, opens, opened, closed, says, looks } = app
    await it.turn()
    await it.pick(ID)
    await it.act('tall')
    await it.act('first')
    await it.settled()
    await it.turn()
    const put = [`${ID}, tall`, 'almanac.sails, small']
    await holds('the user has made one tall, and put it first', await it.stands(), put)
    await served.serviceMissed('no_answer')
    await restarted(served, page)
    await it.reload()
    await comes('after a restart with the service down each stands in its place, at its size and with its icon, and says that it could not load, and why', async () => [await it.stands(), await says(ID).catch(() => null), await says('almanac.sails').catch(() => null), await page.$$eval(`${DASHBOARD} [data-testid=panel-mark]`, (marks) => marks.map((mark) => mark.dataset.mark))], [put, ...Array(2).fill(['Could not load.', REASONS.no_answer[0]]), ['icon', 'icon']], PATIENCE)
    await looks('after a restart with the service down')
    await opened(ID)
    await holds('and opened it says what to do', await opens(), REASONS.no_answer)
    await closed()
    await page.evaluate(() => (window.__same = true))
    await served.serviceMissed(null)
    await reaches('and once the service is back it has the day', [app, async () => [await it.stands(), await says(ID)], [put, SAYS.twelve.tall]])
  })
}

const FOLLOWS = 'the stub tells no App of a change, and is not begun again'
const JOURNEYS = [
  { run: alike, once: true },
  { run: eachDay },
  { run: eachSize, once: true },
  { run: asTheClockGoes, once: true },
  { run: whileItIsOpen, once: true },
  { run: atMidnight, once: true },
  { run: eachReason, stubAlone: 'a service is missed for one reason at a time, and here five stand side by side; that the server says each as the stub does is held by alike' },
  { run: strangeIcons, once: true, stubAlone: 'the server gives on no such icon' },
  { run: follows, realAlone: FOLLOWS },
  { run: goneAndBack, realAlone: FOLLOWS },
  { run: storeLost, realAlone: FOLLOWS },
  { run: begunAgain, realAlone: FOLLOWS },
]

await run(JOURNEYS)
