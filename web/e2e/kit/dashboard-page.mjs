// The dashboard's page, kit/pages/dashboard-page.vue, driven by e2e/kit.mjs in
// each of its modes: whole, at three, twelve and forty tiles, each in a view
// that scrolls beneath its top, and in each of its states.
//
// First, its tiles on the wall, and every size of those whose words are the
// longest there are and of those that could not be read. At every width of a
// phone and of a laptop, and with the text at twice its size too, they stand
// with no hole between them and none over another. Each fills its place, and is
// by itself as high as its rows and the gaps between those, and no higher for
// what it holds: no letter of it is cut through, in a browser that cannot count
// the lines of a room either, nothing of it passes a side, and every control
// of it is as large as a target; and what leads it has every line that its
// title could give up for it. One that could not be read has under that why,
// whole, where there is room for all of it, and nothing of it where there is
// not. The wall has one column where two would no longer hold a word. So it is
// with a row and a gap of other sizes, each of which is said in one place. In
// larger text the page's title is whole too, on a line of its own where the
// controls of the top leave it too little room on theirs, and no tile moves for
// that as arranging begins.
//
// Then what a finger does on the phones, by real touch events, and the mouse
// on the laptops: a swipe scrolls, a tap opens a tile or says a question's
// number, and a rest lifts a tile and begins arranging with it in the same
// hand. One is carried by its title, by a question on it, and on a wall of one
// column, and is not pressed; what is let go is picked, and says the order of
// every panel; Escape, and a gesture the system takes, ask for nothing; and
// each of them, lifted and let go where it is, asks for nothing either. The
// keyboard alone does every arrangement, from Edit to Done, and the focus is
// told after each step.
//
// An answer moves no tile, whatever it brings: a queue read again with fewer
// questions, or with none, stands as it stood, and so does each tile that is read
// for the first time as what it holds comes, at every size.
//
// The page is still, to the point and in every frame, where a press or a tile
// that is carried costs the wall a row, among the tiles and at the very end of
// the page, which has nothing empty at its foot once that is out of sight; and
// so it is where what was asked for is given only later, under another tile in
// the hand. The bar stands at the foot of what is seen, and what is picked or
// moved by a press is brought clear of it and of the top. There is one notice
// at a time, whose control says so, and on every phone, in large text too, Done
// can be pressed over it. One that came while the page was arranged stays where
// it is as that ends, and none moves a tile as it comes or goes there; the room
// that one leaves over the tiles is closed as arranging ends, and no sooner.
//
// Held by the App's own store, over a server that answers as late as it is told
// to, refuses, or is not reached (kit/made-up-server.ts), fast presses on one
// control each count, a second tile moved leaves the first where it was put,
// and an answer moves nothing, also under a tile in the hand and after Done, and
// where it brings what a panel just shown holds. A tile that is held still has
// moved nothing, whatever comes under it, and asks for no order. A change that was not kept is
// said, whatever is done meanwhile and kept after it, until its Retry has it
// made again where the tiles are by then, or the server says that it has it. The
// page follows that tile wherever it goes, after Done too. So it is of a size,
// whose tile is as it was, with the page where it stood, until its Retry.
//
// Last, the work of one frame of a drag at forty real tiles is measured with
// the processor slowed four times, and said.

import { TAKES } from '../drive.mjs'
import { inksBack, inksOff, leastUnder } from '../pixels.mjs'
import { asOlder, causes, endedLines, fixtures, givesWay, keptToRows, lowestOf, wholeWords } from './panel-look.mjs'
import { WIDTHS, gridOf, handOf, highOf, least, samePlace, standing, wait } from './wall-look.mjs'
import { timeFrames, timesSaid } from './wall.mjs'

export { fixtures }

const COUNTS = [3, 12, 40]
// Those, and the one of tiles whose words are the longest there are and of
// those that say why they could not be read, and how many it has.
const WALLS = [...COUNTS, 'longest']
const LONGEST = 84
// How many panels are not shown, beside those of each count.
const AWAY = 11
// The narrowest that a column may be where there are more than one, in widths
// of the page's text.
const NARROWEST = 8
const isTooNarrow = (columns, width, gap, text) => columns > 1 && (width - (columns - 1) * gap) / columns < NARROWEST * text - 0.5
// How long a finger rests to lift a tile while the page is read, and how much
// longer it is given.
const LONG = 500
const MORE = 80
// How much of the view the hand moves the page by, at either edge.
const EDGE = 72
// The tile that is carried, by its number: the one that asks. And a small one,
// for a wall of one column, on which the first is as high as most of the window.
const ID = '1'
const SMALL = '10'
const TITLE = '[data-testid=tile-title]'
const QUESTION = 'li:nth-child(1) button'
const PICK = '[data-testid=tile-pick]'

export default async function dashboardPage(kit) {
  const { page, mode, check, state, press, settle, shoot, section } = kit
  const byTouch = mode.viewport.hasTouch
  const root = (name) => state(`dashboard-${name}`)
  const part = (name, handle) => `${root(name)} [data-testid=${handle}]`
  // A page as it stands, and whether a tile on it is clear of the top and of
  // what stands at the foot, the bar with whatever is said over it.
  const look = async (name) => {
    const now = await page.$eval(root(name), pageNow)
    return { ...now, focus: await page.evaluate(focusNow), isClear: (id) => {
      const { y, height } = now.tiles.find((tile) => tile.id === id)
      return y > now.seen.from - 1 && y + height < (now.foot ?? now.seen.to) + 1
    } }
  }
  const control = (name, id, within) => `${root(name)} [data-testid=dashboard-tile][data-panel="${id}"] ${within}`
  const hand = await handOf(page, byTouch)
  await page.waitForFunction((where) => [...document.querySelectorAll(`${where} [data-slot=picture] img`)].every((img) => img.complete), {}, section)
  // The panels each was given, to be given again.
  await page.$eval(section, (section) => {
    window.dashboards = { given: new Map() }
    for (const stand of section.querySelectorAll('[data-said]')) stand.dispatchEvent(new CustomEvent('kit-give', { detail: (stood) => window.dashboards.given.set(stand, { ...stood }) }))
  })
  const give = async (name, more) => {
    await page.$eval(root(name), (stand, more) => stand.dispatchEvent(new CustomEvent('kit-give', { detail: (stood) => Object.assign(stood, more) })), more)
    await settle()
  }
  // A window of another size, which the page's view fills.
  const windowOf = async (name, width, height) => {
    await page.setViewport({ ...mode.viewport, width, height })
    await give(name, { high: height })
    await wait(120)
  }
  // One of them as it was given, or with more, its view filling the window and
  // scrolled to `top`; and what it is then.
  const bring = async (name, more = null, top = 0) => {
    await page.$eval(root(name), (stand) => {
      stand.dispatchEvent(new CustomEvent('kit-give', { detail: (stood) => Object.assign(stood, window.dashboards.given.get(stand)) }))
      stand.scrollIntoView({ block: 'start' })
    })
    await settle()
    if (more) await give(name, more)
    await page.$eval(part(name, 'view'), (view, top) => (view.scrollTop = top), top)
    await settle()
    return look(name)
  }
  const edit = (name, top) => bring(name, { arranging: true }, top)
  // A press where something is, and nothing scrolled for it.
  const tap = async (selector, where = middle) => {
    const { x, y } = await page.$eval(selector, where)
    if (byTouch) await page.touchscreen.tap(x, y)
    else {
      await page.mouse.click(x, y)
      await page.mouse.move(0, 0)
    }
    await settle()
  }
  // Edit or Done, pressed once it takes a press: as it becomes the other it takes
  // none in its first moments, by a key or a script either (DashboardTop.vue).
  const turn = async (name, press = () => tap(part(name, 'dashboard-edit'))) => {
    await wait(TAKES)
    await press()
  }
  const byScript = (name) => page.$eval(part(name, 'dashboard-edit'), (button) => button.click())
  const focused = () => page.evaluate(focusNow)
  const key = async (...names) => {
    for (const name of names) await page.keyboard.press(name)
    await settle()
    return focused()
  }

  // ----- The tiles on the wall.
  // What is wrong with how the tiles stand, on each of the walls, and how many
  // columns those have.
  const wrong = async () => {
    const problems = []
    const grid = await gridOf(page)
    const text = await page.evaluate(() => parseFloat(getComputedStyle(document.documentElement).fontSize))
    for (const name of WALLS) {
      const { tiles, width, columns } = await look(name)
      if (tiles.length !== (COUNTS.includes(name) ? name : LONGEST)) problems.push(`${name}: ${tiles.length} tiles`)
      if (isTooNarrow(columns, width, grid.gap, text) || (columns === 1 && !isTooNarrow(2, width, grid.gap, text))) problems.push(`${name}: ${columns} columns in ${width}, in text of ${text}`)
      problems.push(...[...standing(tiles, width, columns, grid.gap), ...fitting(tiles, grid)].map((problem) => `${name}: ${problem}`))
    }
    return problems
  }
  // The causes of those that could not be read, each tile named by its number.
  const why = async () => {
    await page.$eval(root('longest'), numbered, true)
    const found = await page.$eval(root('longest'), causes)
    await page.$eval(root('longest'), numbered, false)
    return found
  }
  // What is wrong with their words, their controls and their sides; and the
  // words again, as an older browser draws them, which has no ellipsis.
  const said = async () => {
    const problems = await page.$eval(section, (section) => [...window.e2e.controls(section).problems, ...window.e2e.pastTheSide(section.querySelectorAll('*')), ...(document.documentElement.scrollWidth > window.innerWidth ? [`the page is ${document.documentElement.scrollWidth} wide`] : [])])
    for (const name of WALLS) for (const holds of [wholeWords, endedLines, keptToRows]) problems.push(...(await page.$eval(`${root(name)} [data-slot=wall]`, holds, false)).map((problem) => `${name}: ${problem}`))
    await page.$eval(section, asOlder, true)
    const older = await wrong()
    for (const name of WALLS) older.push(...await page.$eval(`${root(name)} [data-slot=wall]`, wholeWords, false))
    older.push(...(await why()).problems)
    await page.$eval(section, asOlder, false)
    return { problems, older }
  }
  // The page's text at a size, or at its own, by "".
  const inText = async (size) => {
    await page.evaluate((size) => (document.documentElement.style.fontSize = size), size)
    await settle()
  }
  for (const width of WIDTHS[byTouch ? 'phone' : 'laptop']) {
    await page.setViewport({ ...mode.viewport, width })
    for (const size of ['100%', '200%']) {
      await inText(size)
      const problems = [...await wrong(), ...await page.evaluate((width) => (window.innerWidth === width ? [] : [`a window of ${window.innerWidth}`]), width)]
      check(`at ${width}, the text at ${size}, 3, 12 and 40 tiles and those of the longest words stand with no hole and none over another, each as high as its rows, and none higher for what it holds, in columns that each hold a word`, problems.length === 0, problems.join(' | '))
      if (width === 320) await shoot(root(12), `kit-dashboard-12-at-320${size === '200%' ? '-twice-as-large' : ''}`)
      const given = await page.$eval(section, givesWay)
      check(`and there what leads a tile has every line that its title could give up for it, and no title gives one up for nothing`, given.length === 0, given.join(' | '))
      const reasons = await why()
      check(`and there a tile that could not be read has why under that, whole, where it has room for all of it, and no line of it where it has not, and there are tiles of both`, reasons.problems.length === 0 && reasons.drawn.length > 0 && reasons.gone.length > 0, JSON.stringify(reasons))
      const { problems: words, older } = await said()
      check(`and there no letter is cut through, from below or from the side, no hairline runs through a row's words, nothing passes a side, and every control is 44 by 44 at the least`, words.length === 0, words.join(' | '))
      check(`nor is a letter in a browser that cannot count the lines of a room, where the tiles stand the same`, older.length === 0, older.join(' | '))
      const cramped = []
      for (const [name, handle] of [['missed', 'dashboard-notice'], ['silent', 'dashboard-notice'], ['failed', 'dashboard-failed'], ['refused', 'dashboard-refused']]) {
        const broken = await page.$eval(part(name, handle), wholeWords)
        const isUnder = await page.$eval(part(name, handle), (notice) => notice.querySelector('button').getBoundingClientRect().top > notice.querySelector('[role=alert]').getBoundingClientRect().bottom - 1)
        cramped.push(...broken.map((problem) => `${name}: ${problem}`), ...(isUnder === (byTouch && size === '200%') ? [] : [`${name}: Retry is ${isUnder ? 'under' : 'beside'} its words`]))
        if (width === 320) await shoot(part(name, handle), `kit-dashboard-${name}-notice-at-320${size === '200%' ? '-twice-as-large' : ''}`)
      }
      check('and there no notice breaks a word, and its Retry goes under the words where they have too little room beside it', cramped.length === 0, cramped.join(' | '))
      // The same page while it is arranged, with a tile picked.
      await edit(12)
      await tap(control(12, ID, PICK))
      const bar = await page.$eval(root(12), arrangedNow)
      if (width === 320) await shoot(root(12), `kit-dashboard-12-arranged-at-320${size === '200%' ? '-twice-as-large' : ''}`)
      check(`and there, arranged, nothing passes a side, every control is 44 by 44, and the bar's title has room for a word`, bar.length === 0, bar.join(' | '))
      await bring(12)
    }
    await inText('')
  }
  // The title in the top, where larger text leaves it no room between the controls.
  if (byTouch) {
    const titled = []
    for (const [width, size] of [[320, '150%'], [320, '200%'], [390, '200%'], [430, '200%']]) {
      await page.setViewport({ ...mode.viewport, width })
      await inText(size)
      const tops = []
      for (const [state, says, begin] of [['read', 'Dashboard', bring], ['arranged', 'Edit dashboard', edit]]) {
        await begin(12)
        const title = await page.$eval(root(12), titleNow)
        tops.push(title.top)
        if (title.says !== says || title.takes > title.room || title.aside > 1 || title.top !== tops[0] || title.under < 0) titled.push(`at ${width}, the text at ${size}, ${state}: ${JSON.stringify(title)}`)
        if (width === 320 && size === '200%') await shoot(part(12, 'dashboard-top'), `kit-dashboard-title-${state}-at-320-twice-as-large`)
      }
    }
    await bring(12)
    await inText('')
    check('in larger text the title is whole and in the middle, as the page is read and as it is arranged, in a top as high in both, of which the first tile stands clear', titled.length === 0, titled.join(' | '))
  }
  await page.setViewport(mode.viewport)
  await settle()
  await page.evaluate(theme, { '--min-height-panel-row': '80px', '--gap-panel': '20px' })
  await settle()
  const { problems: cut, older: cutOlder } = await said()
  const [{ grid: themed }, others] = [await look(12), [...await wrong(), ...cut, ...cutOlder, ...await page.$eval(section, givesWay), ...(await why()).problems]]
  await page.evaluate(theme, { '--min-height-panel-row': '', '--gap-panel': '' })
  await settle()
  check('and so they do with a higher row and a wider gap in the theme, which the wall and its tiles take from there alike', themed === '80px 20px' && others.length === 0, JSON.stringify([themed, ...others]))
  const grid = await gridOf(page)
  const row = grid.row + grid.gap

  // ----- The page as it is read.
  const letGo = async (name) => {
    await hand.up()
    await wait(120)
    await settle()
    return look(name)
  }
  // Takes hold where a control of the tile `id` is, as long as it takes for
  // one to be lifted: on the page as it is read, or arranged.
  const lift = async (name, id, within, rest = 0) => {
    const at = await page.$eval(control(name, id, within), middleInView)
    if (byTouch && rest) {
      await hand.down(at.x, at.y)
      await wait(rest + MORE)
    } else await hand.lift(at.x, at.y)
    return at
  }

  await bring(12)
  if (byTouch) {
    const { x, y } = await page.$eval(control(12, '3', TITLE), middle)
    await hand.down(x, y)
    await hand.to(x, y - 300, 10)
    await hand.up()
    await wait(500)
    const swiped = await look(12)
    check('a swipe that begins on a tile scrolls the page, and lifts, opens and picks nothing', swiped.top > 150 && swiped.said === '' && !swiped.isArranging, JSON.stringify([swiped.top, swiped.said]))
  }
  await bring(12)
  await tap(control(12, '3', TITLE))
  await tap(control(12, ID, QUESTION))
  const pressed = await look(12)
  check('a press on a tile says that it is to be opened, and one on a question its number', pressed.said === 'open 3 | reply 1 4', pressed.said)
  const quoted = await page.$eval(control(12, ID, '[data-slot=block-question][data-state=quoted]'), (element) => element.textContent).catch(() => null)
  check('and a question that then stands in the message says so on its tile', quoted?.includes('In your message') ?? false, quoted)

  // Another answer: of the questions that the first asks, fewer or none; and of a
  // tool just shown, its line, or rows where it asks for some.
  const strange = []
  const answered = async (name, more) => {
    const before = await look(name)
    await page.$eval(root(name), (stand, more) => stand.dispatchEvent(new CustomEvent('kit-give', { detail: (stood) => (stood.panels = stood.panels.map((panel) => (panel.id === more.id ? { ...panel, ...more, blocks: more.asks === undefined ? more.blocks : panel.blocks.map((block) => ({ ...block, items: block.items.slice(0, more.asks) })) } : panel))) })), more)
    await settle()
    const after = await look(name)
    if (!before.tiles.every((tile, at) => samePlace(tile, after.tiles[at])) || before.tiles.some(({ own }, at) => own !== after.tiles[at].own)) strange.push(`at ${name}, ${JSON.stringify(more)}: ${JSON.stringify(before.tiles.filter((tile, at) => !samePlace(tile, after.tiles[at])).map(({ id }) => id))} moved`)
  }
  for (const name of [12, 40]) {
    await bring(name)
    for (const more of [{ asks: 1 }, { blocks: [{ kind: 'text', text: 'Nothing waiting.' }], count: null }]) {
      await answered(name, { id: ID, ...more })
      if (name === 12) await shoot(root(name), `kit-dashboard-12-asked-${more.asks ?? 0}`)
    }
    for (const size of ['small', 'wide', 'tall']) for (const rows of [null, 3]) {
      const tool = { id: '3', size, rows, title: 'Trains', mark: 'tool', tool: 'connection:trains', state: 'connected', failure: null, count: null, asOf: null }
      const line = { kind: 'text', text: '4 tools' }
      await page.$eval(root(name), (stand, tool) => stand.dispatchEvent(new CustomEvent('kit-give', { detail: (stood) => (stood.panels = stood.panels.map((panel) => (panel.id === tool.id ? { ...panel, ...tool, at: null, blocks: [] } : panel))) })), tool)
      await settle()
      for (const blocks of [[line], [], [{ kind: 'questions', items: [{ number: 1, asks: 'answer', question: 'Which train?', suggestion: null, why: null, file: null, fileName: null, picture: null, time: null, answered: false }] }], [line, line]]) await answered(name, { ...tool, at: 'read', blocks })
    }
  }
  check('an answer moves no tile and makes none higher or lower, whatever it brings: one question in place of three, and none; and of a tool just shown a line, nothing, a row or two blocks, at every size', strange.length === 0, strange.join(' | '))

  // By Tab, through every tile and what each holds that can be pressed.
  for (const name of COUNTS) {
    const { order } = await bring(name)
    await page.$eval(part(name, 'dashboard'), (element) => element.focus({ preventScroll: true }))
    const passed = []
    for (let step = 0; step < 200; step += 1) {
      const { panel } = await key('Tab')
      if (panel === null && passed.length) break
      if (panel !== null && passed.at(-1) !== panel) passed.push(panel)
    }
    check(`at ${name}, Tab goes through the tiles in the order they are drawn`, passed.join() === order, JSON.stringify([passed.join(), order]))
  }
  await page.evaluate(() => document.activeElement.blur())

  // A rest lifts a tile, and Edit begins with it in the hand.
  if (byTouch) {
    const before = await bring(12)
    const at = await page.$eval(control(12, ID, QUESTION), middle)
    await hand.down(at.x, at.y)
    await wait(LONG - 120)
    const waiting = await look(12)
    await wait(120 + MORE)
    const lifted = await look(12)
    await shoot(root(12), 'kit-dashboard-12-lifted', { captureBeyondViewport: false })
    await hand.to(at.x, at.y + 330, 16)
    await settle()
    const carried = await look(12)
    await shoot(root(12), 'kit-dashboard-12-moving', { captureBeyondViewport: false })
    const dropped = await letGo(12)
    await shoot(root(12), 'kit-dashboard-12-dropped')
    check('a finger that rests half a second on a question lifts its tile, and not before, and the page says that arranging begins', waiting.held === null && lifted.held === ID && lifted.said === `${pressed.said} | edit` && lifted.isArranging, JSON.stringify([waiting.held, lifted.held, lifted.said]))
    check('no tile has moved for it, and the one in the hand is picked, with the bar away', lifted.order === before.order && lifted.tiles.every((tile, at) => samePlace(tile, before.tiles[at])) && lifted.picked === ID && lifted.bar === null, JSON.stringify([lifted.order, lifted.picked, lifted.bar]))
    check('the same finger carries it on to another place', carried.held === ID && carried.order !== before.order && carried.said === lifted.said, JSON.stringify([carried.order, carried.said]))
    check('let go, it is no press, says the order of every panel, those not shown among them, and is the one picked, with the bar back', dropped.held === null && dropped.said.startsWith(`${lifted.said} | arrange `) && dropped.asked.length === 12 + AWAY && dropped.asked.slice(0, 12).join() === dropped.given && dropped.picked === ID && dropped.bar !== null, JSON.stringify(dropped.said))
    const spoken = `Work queue: ${dropped.order.split(',').indexOf(ID) + 1} of 12`
    check('and where it stands is heard', dropped.spoken === spoken && dropped.order === carried.order, JSON.stringify([dropped.spoken, spoken]))
  }

  // ----- Carried, by what a tile holds, and what is then heard of it.
  // Takes the tile `id` by the middle of a control in it and carries it to
  // where another stands, by their upper edges, the furthest from there that
  // the finger or the mouse can reach in what is seen without moving the page;
  // and gives the page as it is then.
  const carry = async (name, id, within, rest) => {
    const at = await lift(name, id, within, rest)
    const { tiles, seen, top, end } = await look(name)
    const one = tiles.find((tile) => tile.id === id)
    const reached = (tile) => [at.x + tile.x + tile.width / 2 - one.x - one.width / 2, at.y + tile.y - one.y]
    // An edge that the page can go no further by moves nothing.
    const isSeen = ([, y]) => y > (top > 0 ? seen.from + EDGE : 10) && y < seen.to - (top < end ? EDGE : 10)
    const [other] = tiles.filter((tile) => tile.id !== id && isSeen(reached(tile))).toSorted((a, b) => Math.hypot(b.x - one.x, b.y - one.y) - Math.hypot(a.x - one.x, a.y - one.y))
    await hand.to(...reached(other), 14)
    await settle()
    return look(name)
  }
  // The tile `id` carried from the page as it is read, by a control in it that
  // has the focus, as by a keyboard; the mouse carries one only as the page is
  // arranged, and there from over that control.
  const carried = async (where, name, id, what, within) => {
    await bring(name, byTouch ? {} : { arranging: true })
    const before = await look(name)
    const by = byTouch ? within : PICK
    await page.$eval(control(name, id, by), (element) => element.focus({ preventScroll: true }))
    const held = await carry(name, id, within, byTouch ? LONG : 0)
    await page.keyboard.press('Enter')
    const dropped = await letGo(name)
    check(`${where}, a tile carried by its ${what} takes another place, and that is no press`, held.held === id && dropped.held === null && dropped.order !== before.order && !/open|reply/.test(dropped.said.slice(before.said.length)), JSON.stringify({ held: held.held, order: [before.order, dropped.order], said: dropped.said }))
    check('and while it is held all it holds is inert, under the finger and to a key', held.controls > 1 && held.answering.length === 0, JSON.stringify([held.controls, held.answering]))
    check('and let go, the control that picks it has the focus', dropped.focus.panel === id && dropped.focus.handle === 'tile-pick', JSON.stringify(dropped.focus))
    await tap(control(name, id, PICK), middleInView)
    const after = await look(name)
    check('and a press on that control then is one', dropped.picked === id && after.picked === null && after.said === dropped.said, JSON.stringify([dropped.picked, after.picked, after.said]))
  }
  for (const name of COUNTS) for (const [what, within] of [['title', TITLE], ['question', QUESTION]]) await carried(`at ${name}`, name, ID, what, within)

  // On a wall of one column, as large text makes it: a laptop's is one in a
  // window that is narrower, though wide enough for the top to stay one row, since
  // under two no other place is in reach without the page being moved.
  if (!byTouch) await page.setViewport({ ...mode.viewport, width: 540 })
  await inText('200%')
  const { columns: one } = await look(12)
  await carried(`at 12, of ${one} column`, 12, SMALL, 'title', TITLE)
  await inText('')
  await page.setViewport(mode.viewport)
  await settle()
  check('and that wall was of one column, with the text at 200%', one === 1, one)

  // With the focus nowhere: a mouse gives it to what it presses, unseen.
  await page.evaluate(() => document.activeElement.blur())
  await edit(3)
  const plain = await carry(3, ID, TITLE)
  const after = await letGo(3)
  check('a tile that is carried and let go has no ring round it', plain.held === ID && after.held === null && !after.focus.isRinged, JSON.stringify([plain.held, after.focus]))

  // Put back, with the finger or the mouse still down.
  for (const [how, focus] of [['Escape', true], ['Escape', false], ...(byTouch ? [['the system', true]] : [])]) {
    const before = await edit(12)
    if (focus) await page.$eval(control(12, ID, PICK), (element) => element.focus({ preventScroll: true }))
    else await page.evaluate(() => document.activeElement.blur())
    const gone = await carry(12, ID, TITLE)
    if (how === 'Escape') await page.keyboard.press('Escape')
    else await hand.cancel()
    await settle()
    const back = await look(12)
    const end = how === 'Escape' ? await letGo(12) : back
    check(`one put back by ${how} asks for nothing, is where it was and picked, with the bar back, and letting go is no press${focus ? ', and it has the focus' : ''}`, gone.order !== before.order && back.held === null && back.order === before.order && end.said === before.said && end.picked === ID && end.bar !== null && (!focus || end.focus.panel === ID), JSON.stringify([before, gone, back, end].map(({ order, focus, said, picked }) => ({ order, focus, said, picked }))))
  }

  // Done with one still in the hand, by a key, or by another finger.
  await edit(12)
  const taken = await carry(12, ID, TITLE)
  await page.$eval(part(12, 'dashboard-edit'), (button) => button.focus({ preventScroll: true }))
  await turn(12, () => page.keyboard.press('Enter'))
  await settle()
  const put = await look(12)
  const free = await letGo(12)
  await turn(12)
  const begun = await look(12)
  check('Done with a tile still in the hand puts it down where it was, asks for no order after, keeps the focus, and leaves none picked as Edit begins again', taken.held === ID && put.held === null && put.order !== taken.order && put.said === `${taken.said} | done`.replace(/^ \| /, '') && free.said === put.said && free.focus.handle === 'dashboard-edit' && begun.isArranging && begun.picked === null, JSON.stringify([put.held, put.said, free.said, free.focus, begun.picked]))

  // Each of them, lifted and let go where it is; and those of the longest
  // words that have more rows than their own there, to close a hole.
  const liftEach = async (name, isLifted) => {
    const strayed = []
    let stood = await edit(name)
    const lifted = stood.tiles.filter(isLifted)
    for (const { id } of lifted) {
      await lift(name, id, PICK)
      const { held } = await look(name)
      const now = await letGo(name)
      if (held !== id || now.held !== null || now.order !== stood.order || now.said !== stood.said || now.picked !== id) strayed.push(`${id}, held as ${held}: ${stood.order} to ${now.order}, said "${now.said}", picked ${now.picked}`)
      stood = now
    }
    return { lifted: lifted.length, strayed }
  }
  const forty = await liftEach(40, () => true)
  check('each of the forty, lifted and let go where it is, keeps its place, asks for nothing and is picked', forty.lifted === 40 && forty.strayed.length === 0, forty.strayed.join(' | '))
  const grown = await liftEach('longest', ({ height, own }) => height > own + 1)
  check('and so does each that is higher in its place than by itself', grown.lifted > 0 && grown.strayed.length === 0, `${grown.lifted}: ${grown.strayed.join(' | ')}`)

  // A holder that takes nothing: the tile goes home, and nothing is said.
  await edit('refused')
  const own = await look('refused')
  await page.$eval(control('refused', ID, PICK), (element) => element.focus({ preventScroll: true }))
  const aloft = await carry('refused', ID, TITLE)
  await shoot(root('refused'), 'kit-dashboard-refused-moving', { captureBeyondViewport: false })
  const home = await letGo('refused')
  await shoot(root('refused'), 'kit-dashboard-refused-picked')
  check('a tile whose order is not taken goes home, and nothing is heard of it', home.order === own.order && home.said.startsWith('arrange ') && home.spoken === '' && home.picked === ID, JSON.stringify([home.said, home.spoken, home.order]))
  check('why a change was not kept gives way to a tile in the hand, as the bar does, and is there again once that is let go', own.refused !== null && aloft.held === ID && aloft.refused === null && home.refused !== null, JSON.stringify([own.refused, aloft.refused, home.refused]))
  await press(`${part('refused', 'dashboard-refused')} button`)
  const again = await look('refused')
  check('why a change was not kept is an alert over the bar, and its Retry says so', again.said === `${home.said} | again` && again.refused.words === 'The panels have changed. Try again.' && again.refused.bottom <= again.bar.top, JSON.stringify([again.said, again.refused, again.bar]))

  // ----- By the keyboard alone, from Edit to Done.
  const told = []
  const step = async (name, keys, wanted) => {
    const focus = await key(...keys)
    const now = await look(name)
    const found = wanted(now, focus)
    if (!found) told.push(`${keys.join(' ')}: ${JSON.stringify([focus, now.said.split(' | ').at(-1), now.picked, now.order])}`)
    return now
  }
  const isAt = (focus, panel, handle) => focus.panel === panel && focus.handle === handle
  await bring(40)
  await page.$eval(part(40, 'dashboard-edit'), (button) => button.focus({ focusVisible: true }))
  await turn(40, () => step(40, ['Enter'], (now, focus) => now.isArranging && focus.handle === 'dashboard-edit' && focus.name === 'Done'))
  await step(40, ['Tab'], (_, focus) => isAt(focus, ID, 'tile-pick'))
  await page.$eval(control(40, '40', PICK), (button) => button.focus({ focusVisible: true }))
  // The last of forty is first in two presses.
  await step(40, ['Enter'], (now, focus) => now.picked === '40' && isAt(focus, '40', 'arrange-first'))
  await step(40, ['Enter'], (now, focus) => now.order.startsWith('40,') && isAt(focus, '40', 'arrange-first') && focus.isOff && now.spoken.endsWith(': 1 of 40') && now.isClear('40'))
  await step(40, ['ArrowRight'], (_, focus) => isAt(focus, '40', 'arrange-earlier') && focus.isOff)
  await step(40, ['ArrowRight', 'Enter'], (now, focus) => !now.order.startsWith('40,') && isAt(focus, '40', 'arrange-later'))
  await step(40, ['ArrowRight', 'ArrowRight', 'Enter'], (now, focus) => now.said.endsWith('size 40 wide') && isAt(focus, '40', 'arrange-wide') && now.tiles.find(({ id }) => id === '40').size === 'wide')
  await step(40, ['ArrowRight', 'Space'], (now, focus) => now.said.endsWith('size 40 tall') && isAt(focus, '40', 'arrange-tall'))
  await step(40, ['Escape'], (now, focus) => now.picked === '40' && isAt(focus, '40', 'tile-pick'))
  const beside = (await look(40)).order.split(',')
  const next = beside[beside.indexOf('40') + 1]
  await step(40, ['Enter', 'Enter'], (now, focus) => now.picked === '40' && focus.panel === '40' && focus.isInBar)
  await page.$eval(part(40, 'arrange-hide'), (button) => button.focus({ focusVisible: true }))
  await step(40, ['Enter'], (now, focus) => now.said.endsWith('choose 40 false') && now.picked === null && isAt(focus, next, 'tile-pick'))
  await page.$eval(`${part(40, 'not-shown')} [data-panel="40"]`, (button) => button.focus({ focusVisible: true }))
  await step(40, ['Enter'], (now, focus) => now.said.endsWith('choose 40 true') && now.picked === '40' && isAt(focus, '40', 'tile-pick') && now.isClear('40'))
  await page.$eval(part(40, 'dashboard-edit'), (button) => button.focus({ focusVisible: true }))
  await turn(40, () => step(40, ['Enter'], (now, focus) => !now.isArranging && focus.handle === 'dashboard-edit' && focus.name === 'Edit dashboard' && now.bar === null))
  check('every arrangement is made by the keyboard alone, from Edit to Done, the last of forty first in two presses, and the focus is told after each step', told.length === 0, told.join(' | '))
  await page.evaluate(() => document.activeElement.blur())

  // The focus goes with what has it, and never to nothing.
  await bring(12)
  await page.$eval(control(12, '3', TITLE), (title) => title.focus({ focusVisible: true }))
  await page.$eval(root(12), (stand) => stand.dispatchEvent(new CustomEvent('kit-give', { detail: (stood) => (stood.panels = stood.panels.filter(({ id }) => id !== '3')) })))
  await settle()
  const heir = await focused()
  check('a panel that goes while its tile has the focus gives it to the tile that comes next', heir.panel === '4' && heir.handle === 'tile-title' && heir.isRinged, JSON.stringify(heir))
  if (byTouch) {
    // The bar goes away under the finger that carries another tile, and is back.
    await edit(12)
    await tap(control(12, ID, PICK))
    await tap(part(12, 'arrange-later'))
    const before = await look(12)
    const away = await carry(12, '3', PICK)
    const back = await letGo(12)
    check('while a tile is in the hand the bar is neither seen nor reached, and the focus that was in it is there once the bar is back, about that tile', before.focus.isInBar && away.order !== before.order && away.bar === null && away.focus.name === null && back.picked === '3' && back.bar !== null && back.focus.panel === '3' && back.focus.isInBar, JSON.stringify([before.focus, away.focus, back.focus, back.picked]))
  }
  await edit('none')
  await turn('none', () => byScript('none'))
  await settle()
  await page.$eval(`${root('none')} [data-testid=dashboard-empty] + button`, (button) => button.focus({ focusVisible: true }))
  await key('Enter')
  const nothing = await look('none')
  await shoot(root('none'), 'kit-dashboard-none-arranged')
  check('where nothing is shown, Edit gives the focus to the first panel that is not', nothing.isArranging && nothing.focus.panel !== null && nothing.focus.name.startsWith('Show '), JSON.stringify(nothing.focus))
  const groups = await page.$$eval(`${part('none', 'not-shown')} [data-testid=not-shown-group]`, (groups) => groups.map((group) => [group.querySelector('h3').textContent.replace(/\s+/g, ' ').trim(), group.querySelectorAll('[data-panel]').length]))
  check('what is not shown stands under a heading for each kind of tool, in the registry\'s order, tools of no kind known here last, and more than twelve closed', JSON.stringify(groups) === JSON.stringify([['Account connectors 13', 0], ['Connections 3', 3], ['Built-in tools 3', 3], ['Theophilus 1', 1], ['Other tools 1', 1]]), JSON.stringify(groups))
  await page.evaluate(() => document.activeElement.blur())

  // The last tile hidden, there is no bar, and no room for one.
  await edit(3)
  for (const { id } of (await look(3)).tiles) {
    await tap(control(3, id, PICK), middleInView)
    await tap(part(3, 'arrange-hide'))
  }
  const bare = await page.$eval(root(3), (stand) => {
    const [view, dashboard] = ['view', 'dashboard'].map((name) => stand.querySelector(`[data-testid=${name}]`))
    return { tiles: stand.querySelectorAll('[data-testid=dashboard-tile]').length, foot: stand.querySelectorAll('[data-testid=dashboard-foot]').length, past: view.scrollHeight - Math.round(parseFloat(getComputedStyle(view).paddingTop) + dashboard.offsetHeight) }
  })
  check('once the last tile is hidden there is no bar, and no room at the foot of the page for one', bare.tiles === 0 && bare.foot === 0 && bare.past === 0, JSON.stringify(bare))

  // ----- Where the bar stands, and what is brought clear of it.
  for (const name of [3, 40]) {
    const { end } = await edit(name)
    const stray = []
    await page.$eval(control(name, ID, PICK), (button) => button.click())
    for (const top of [0, end / 3, end, 0]) {
      await page.$eval(part(name, 'view'), (view, top) => (view.scrollTop = top), top)
      await settle()
      const { bar, seen } = await look(name)
      if (!bar || !least(seen.to - bar.bottom, 12)) stray.push(`${top}: ${JSON.stringify([bar, seen])}`)
    }
    check(`at ${name}, the bar stands at the foot of what is seen of the page, wherever that is scrolled`, stray.length === 0, stray.join(' | '))
  }
  const cdp = await page.createCDPSession()
  await cdp.send('Emulation.setSafeAreaInsetsOverride', { insets: { bottom: 34 } })
  await settle()
  const lifted = await look(40)
  await cdp.send('Emulation.setSafeAreaInsetsOverride', { insets: {} })
  check('and clear of a phone\'s home indicator', least(lifted.seen.to - lifted.bar.bottom, 34), JSON.stringify([lifted.bar, lifted.seen]))

  // A tile picked where the bar covers it, or the top, and one that a step
  // takes there.
  await edit(40)
  const covered = []
  for (const [what, by] of [['the bar', (now, tile) => tile.y + tile.height - now.seen.to + 60], ['the top', (now, tile) => tile.y - now.seen.from + 20]]) {
    const before = await look(40)
    const tile = before.tiles.find(({ id }) => id === '20')
    await page.$eval(part(40, 'view'), (view, by) => (view.scrollTop += by), by(before, tile))
    await settle()
    const hid = await look(40)
    await tap(control(40, '20', PICK), what === 'the bar' ? nearTop : nearFoot)
    const now = await look(40)
    const moved = now.top - hid.top
    const [box, was] = [now, hid].map(({ tiles }) => tiles.find(({ id }) => id === '20'))
    const gap = what === 'the bar' ? now.foot - box.y - box.height : box.y - now.seen.from
    const isHid = what === 'the bar' ? was.y + was.height > now.foot : was.y < now.seen.from
    if (now.picked !== '20' || !isHid || !now.isClear('20') || gap > 14) covered.push(`${what}: ${JSON.stringify([now.picked, was, box, gap, moved])}`)
    await tap(control(40, '20', PICK))
  }
  check('a tile that is picked under the bar, or under the top, is brought clear of it and no further', covered.length === 0, covered.join(' | '))
  await tap(control(40, '20', PICK), middleInView)
  const unclear = []
  for (let time = 0; time < 14; time += 1) {
    const handle = time < 9 ? 'arrange-later' : time < 13 ? 'arrange-earlier' : 'arrange-first'
    await tap(part(40, handle))
    const now = await look(40)
    if (!now.isClear('20')) unclear.push(`${handle}: ${JSON.stringify(now.tiles.find(({ id }) => id === '20'))}`)
  }
  check('and so is one that is moved by a press, each time', unclear.length === 0 && (await look(40)).order.startsWith('20,'), unclear.join(' | '))

  // Edit and Done move no tile, but where the page is shorter for it.
  await bring(40)
  const reading = await look(40)
  await turn(40)
  const editing = await look(40)
  await page.$eval(part(40, 'view'), (view) => (view.scrollTop = 500))
  const scrolled = await look(40)
  await turn(40)
  const done = await look(40)
  const same = (one, other) => one.tiles.every((tile, at) => samePlace(tile, other.tiles[at]))
  await turn(40)
  await page.$eval(part(40, 'view'), (view) => (view.scrollTop = view.scrollHeight))
  await settle()
  const last = await look(40)
  await turn(40)
  const ended = await look(40)
  // The wall's end is its lowest tile's, which on a wide one is not the last.
  const wallEnd = Math.max(...ended.tiles.map(({ y, height }) => y + height))
  check('no tile moves as Edit begins or as it ends, but where that leaves the page at its lowest tile', same(reading, editing) && same(scrolled, done) && last.top > ended.end && ended.top === ended.end && least(ended.seen.to - wallEnd, 32), JSON.stringify([reading.top, editing.top, scrolled.top, done.top, last.top, ended.top, ended.end, wallEnd, ended.seen]))
  const title = () => page.$eval(part(40, 'dashboard-title'), (name) => [getComputedStyle(name).opacity, name.checkVisibility(), name.textContent])
  const under = await title()
  await bring(40)
  check('the page\'s name gives way as the tiles pass beneath it, and stays for the ear', under.join() === '0,true,Dashboard' && (await title()).join() === '1,true,Dashboard', JSON.stringify([under, await title()]))

  // ----- The page is still.
  // On a phone's two columns, by a tile near the end of forty: one step earlier
  // gives the wall two rows and one later takes them, and so does the tile made
  // tall and small. First with what is not shown in sight, which a browser
  // would hold still; and then at the very end of a page that has nothing more
  // to show.
  const [NEAR, HIDDEN] = ['38', '37']
  const [GIVES, COSTS, BY] = ['arrange-earlier', 'arrange-later', 2]
  // Watches the page as `act` is done and what follows it comes about.
  const watched = async (name, act) => {
    await page.$eval(part(name, 'view'), watchPage)
    const before = await look(name)
    await act()
    await settle()
    await wait(120)
    const after = await look(name)
    return { before, after, rows: Math.round((after.height - before.height) / row), tops: await page.evaluate(() => window.pageWatch.stop()) }
  }
  const isStill = ({ tops }) => tops.length === 1
  const movedBy = ({ before, after, rows, tops }) => JSON.stringify({ rows, tops, end: [before.end, after.end] })
  const onlyShown = () => page.$eval(root(40), (stand) => stand.dispatchEvent(new CustomEvent('kit-give', { detail: (stood) => (stood.panels = stood.panels.filter(({ shown }) => shown)) })))
  const toEnd = async () => {
    await page.$eval(part(40, 'view'), (view) => (view.scrollTop = view.scrollHeight))
    await settle()
  }
  if (byTouch) {
    const ROWS = [[GIVES, BY], [COSTS, -BY], ['arrange-tall', BY], ['arrange-small', -BY]]
    for (const isAtEnd of [false, true]) {
      await edit(40)
      if (isAtEnd) await onlyShown()
      await settle()
      const { tiles, seen } = await look(40)
      if (isAtEnd) await toEnd()
      else await page.$eval(part(40, 'view'), (view, by) => (view.scrollTop += by), tiles.find(({ id }) => id === NEAR).y - seen.from - 200)
      await settle()
      await tap(control(40, NEAR, PICK))
      const [moved, stood] = [[], []]
      for (const [handle, rows] of ROWS) {
        // The end is lower by what the last press gave the page.
        if (isAtEnd) await toEnd()
        const found = await watched(40, () => tap(part(40, handle)))
        if (found.rows !== rows || !isStill(found)) moved.push(`${handle}: ${movedBy(found)}`)
        stood.push(found.before.isClear(NEAR) && (found.before.top > found.before.end - 1) === isAtEnd)
      }
      check(`${isAtEnd ? 'at the very end of the page' : 'with what is not shown in sight'}, a step and a size that cost the wall a row, or give it one, move the page by nothing, in any frame`, moved.length === 0 && stood.every(Boolean), JSON.stringify([stood, ...moved]))
      if (isAtEnd) {
        // Empty at its foot for now; and once that is out of sight, no more.
        const foot = () => page.$eval(root(40), emptyAtFoot)
        const empty = await foot()
        await page.$eval(part(40, 'view'), (view) => (view.scrollTop -= 400))
        await wait(120)
        const up = await foot()
        await toEnd()
        check('what is then empty at its foot is there no more once the page was scrolled up from it', least(empty, BY * row) && up < 1 && (await foot()) < 1, JSON.stringify([empty, up, await foot()]))
      }
      await tap(control(40, HIDDEN, PICK))
      const hidden = await watched(40, () => tap(part(40, 'arrange-hide')))
      check(`and a tile that is hidden there, which costs it a row, moves the page by nothing either`, hidden.rows === -BY && isStill(hidden) && !hidden.after.order.split(',').includes(HIDDEN), movedBy(hidden))
    }

    // Carried at the very end, until the wall has a row fewer, and then as many
    // again.
    await edit(40)
    await onlyShown()
    await settle()
    await tap(control(40, NEAR, PICK), middleInView)
    await tap(part(40, GIVES))
    await toEnd()
    const { tiles, seen, height } = await look(40)
    const from = tiles.find(({ id }) => id === NEAR)
    const heights = new Set([height])
    const carriedThere = await watched(40, async () => {
      await hand.lift(from.x + 40, from.y + 30)
      for (const other of tiles.filter(({ y, height }) => y > seen.from + EDGE && y + height < seen.to - EDGE)) {
        await hand.to(other.x + 40, other.y + 30, 6)
        await wait(60)
        heights.add((await look(40)).height)
      }
      await page.keyboard.press('Escape')
      await hand.up()
    })
    check('nor does the page move under a tile that is carried at its very end, though the wall has a row fewer and then as many again', heights.size > 1 && isStill(carriedThere) && carriedThere.before.top > carriedThere.before.end - 1, JSON.stringify([[...heights], movedBy(carriedThere)]))
  }

  if (byTouch) {
    // The phone turned just after a press that cost the wall a row at the
    // page's very end.
    const { width, height } = mode.viewport
    const empty = () => page.$eval(root(40), emptyAtFoot)
    await edit(40)
    await onlyShown()
    await settle()
    await tap(control(40, NEAR, PICK), middleInView)
    await tap(part(40, GIVES))
    await toEnd()
    await tap(part(40, COSTS))
    const upright = await empty()
    await windowOf(40, height, width)
    await toEnd()
    const turned = await empty()
    await shoot(root(40), 'kit-dashboard-40-turned', { captureBeyondViewport: false })
    await windowOf(40, width, height)
    check('nothing is kept of the height that the page had upright as the phone is turned, so that its end is not empty', least(upright, BY * row) && turned < 1, JSON.stringify([upright, turned]))
  }

  // By a holder that gives what was asked for later, when another tile is in
  // the hand, far from there.
  const given = (name, ids, more = {}) => page.$eval(root(name), (stand, ids, more) => stand.dispatchEvent(new CustomEvent('kit-give', { detail: (stood) => (stood.panels = ids.map((id) => ({ ...stood.panels.find((panel) => panel.id === id), ...more[id] }))) })), ids, more)
  const lateMoves = []
  for (const [what, asks] of [['a step', () => tap(part(40, 'arrange-first'))], ['a panel shown', () => press(`${part(40, 'not-shown')} [data-panel]`)]]) {
    await edit(40)
    await give(40, { takes: false })
    await tap(control(40, NEAR, PICK), middleInView)
    await asks()
    const { said, asked, given: order } = await look(40)
    const [, id] = said.split(' | ').at(-1).split(' ')
    await lift(40, '12', PICK)
    const late = await watched(40, () => (what === 'a step' ? given(40, asked) : given(40, [...order.split(','), id], { [id]: { shown: true } })))
    if (late.after.given === late.before.given || late.after.held !== '12' || late.after.spoken !== '' || !isStill(late)) lateMoves.push(`${what}: ${JSON.stringify([late.after.held, late.after.spoken])}, ${movedBy(late)}`)
    await page.keyboard.press('Escape')
    await hand.up()
    await settle()
  }
  check('a change that is given only once another tile is in the hand moves the page by nothing, in any frame, and is not heard', lateMoves.length === 0, lateMoves.join(' | '))

  // ----- Held by the App's own store, over a server that answers as late as it
  // is told to, or refuses, or is not reached.
  const ofServer = (fate = null, passes = false) => page.$eval(root(40), (stand, fate, passes) => {
    let found = null
    stand.dispatchEvent(new CustomEvent('kit-give', { detail: (_, server) => {
      if (fate) server.answer(fate)
      if (passes) server.pass()
      found = { waits: server.waits(), order: server.kept().filter(({ shown }) => shown).map(({ id }) => id).join(), sizes: Object.fromEntries(server.kept().map(({ id, size }) => [id, size])) }
    } }))
    return found
  }, fate, passes)
  const answer = async (fate) => {
    await ofServer(fate)
    await settle()
  }
  // Every request that has no answer, and each that comes of one; and then the
  // read that is made again of one that failed, by which that is said.
  const answerAll = async (fate) => {
    for (const passes of [false, true]) {
      await ofServer(null, passes)
      while ((await ofServer()).waits) await answer(fate)
    }
  }
  const [ONE, OTHER] = ['5', '8']
  const tapNow = async (handle) => {
    const { x, y } = await page.$eval(part(40, handle), middle)
    if (byTouch) await page.touchscreen.tap(x, y)
    else await page.mouse.click(x, y)
  }
  const pick = (id) => tap(control(40, id, PICK), middleInView)
  // What the user does, as fast as a finger goes, beginning with one picked.
  const ACTS = {
    'six presses on one control': async () => {
      for (let time = 0; time < 6; time += 1) await tapNow('arrange-later')
    },
    'later, and then earlier': async () => {
      await tapNow('arrange-later')
      await tapNow('arrange-earlier')
    },
    'a second tile moved': async () => {
      await tapNow('arrange-later')
      // Once it no longer glides past.
      await settle()
      await pick(OTHER)
      await tapNow('arrange-first')
    },
  }
  const strayed = { asked: [], late: [], kept: [], not: [] }
  for (const [what, act] of Object.entries(ACTS)) {
    // What a holder makes of it that has nobody to ask.
    const before = await edit(40)
    await pick(ONE)
    await act()
    await settle()
    const wanted = await look(40)
    if (wanted.given === before.given && !what.startsWith('later')) strayed.asked.push(`${what}: moves nothing`)
    for (const fate of ['kept', 'refused', 'lost']) {
      await edit(40)
      await give(40, { served: true })
      await pick(ONE)
      await act()
      await settle()
      const asked = await look(40)
      if (asked.given !== wanted.given || asked.order !== wanted.order) strayed.asked.push(`${what}: ${asked.given}, and not ${wanted.given}`)
      // The answer to the first, by when the others were asked for.
      await answer('kept')
      const late = await look(40)
      if (late.given !== asked.given || late.top !== asked.top || !late.tiles.every((tile, at) => samePlace(tile, asked.tiles[at]))) strayed.late.push(`${what}: ${late.given}, at ${late.top}, from ${asked.top}`)
      const { order: first } = await ofServer()
      await answerAll(fate)
      const [end, { order }] = [await look(40), await ofServer()]
      if (end.wallAt !== late.wallAt) strayed.not.push(`${what}, ${fate}: the wall from ${late.wallAt} to ${end.wallAt}`)
      if (fate === 'kept' && (end.given !== asked.given || order !== asked.given || end.refused !== null)) strayed.kept.push(`${what}: ${end.given}, and at the server ${order}`)
      if (fate !== 'kept' && (end.given !== first || order !== first || (end.refused === null) !== (first === asked.given) || end.top !== late.top)) strayed.not.push(`${what}, ${fate}: ${end.given}, and at the server ${order}, "${end.refused?.words}"`)
    }
  }
  // A tile that is carried while an earlier step has no answer, which comes
  // under it.
  const without = (ids, id) => ids.split(',').filter((each) => each !== id).join()
  const [beneath, unsaid] = [[], []]
  const SILENT_SAVED = { refused: 'Could not save the change.', lost: 'Could not save the change. The server is not responding. As of today at 08:16.' }
  for (const fate of ['kept', 'refused', 'lost']) {
    const { given: whole } = await edit(40)
    await give(40, { served: true })
    await pick(ONE)
    await tap(part(40, 'arrange-first'))
    const { given: stepped } = await look(40)
    const held = await carry(40, '30', PICK)
    const come = await watched(40, () => answer(fate))
    const dropped = await letGo(40)
    await answerAll('kept')
    const [end, { order }] = [await look(40), await ofServer()]
    const wanted = fate === 'kept' ? stepped : whole
    if (fate !== 'kept') {
      // The step asked for again, first, with the one carried where it is.
      if (end.refused) await press(`${part(40, 'dashboard-refused')} button`)
      const again = await look(40)
      await answerAll('kept')
      const { refused, given: last } = await look(40)
      const { order: told } = await ofServer()
      const isSaid = [come.after, dropped, end, again].map(({ refused }) => refused?.words ?? null)
      if (isSaid.join('|') !== ['', SILENT_SAVED[fate], 'Could not save the change.', ''].join('|') || again.given !== [ONE, ...without(dropped.given, ONE).split(',')].join() || last !== again.given || told !== last || refused !== null) unsaid.push(`${fate}: ${JSON.stringify([isSaid, dropped.given, again.given, last, told, refused])}`)
    }
    if (held.held !== '30' || come.after.held !== '30' || !isStill(come) || without(come.after.given, '30') !== without(wanted, '30') || without(dropped.given, '30') !== without(wanted, '30') || dropped.given === wanted || end.given !== dropped.given || order !== dropped.given) beneath.push(`${fate}: ${JSON.stringify([held.held, come.after.held, come.after.given, dropped.given, order])}, ${movedBy(come)}`)
  }
  // One that is held still as an earlier step is lost, near the head and near the
  // foot of what is seen, where that step had moved every tile: it stands where it
  // did before, and asks for nothing.
  const FAR = '30'
  const unstill = []
  let stills = 0
  for (const fate of ['refused', 'lost']) for (const isAtHead of [true, false]) for (const isLeft of [true, false]) {
    const { given: whole, order: drawnWhole } = await edit(40)
    await give(40, { served: true })
    await pick(FAR)
    await tap(part(40, 'arrange-first'))
    await page.$eval(part(40, 'view'), (view) => (view.scrollTop = 300))
    await settle()
    // The lowest that a tile can be pressed is over the bar.
    const { tiles, seen, foot, said } = await look(40)
    const y = isAtHead ? seen.from + 20 : foot - 12
    const tile = tiles.filter(({ x }) => (x < tiles[0].x + 1) === isLeft).find((each) => each.id !== FAR && each.y < y - 2 && each.y + each.height > y + 2)
    if (!tile) continue
    stills += 1
    await hand.lift(tile.x + tile.width / 2, y)
    const held = await look(40)
    const come = await watched(40, () => answer(fate))
    const dropped = await letGo(40)
    await answerAll('kept')
    const { order } = await ofServer()
    if (held.held !== tile.id || come.after.held !== tile.id || come.after.order !== drawnWhole || !isStill(come) || dropped.given !== whole || dropped.said !== said || order !== whole) unstill.push(`${tile.id}, ${fate}, at the ${isAtHead ? 'head' : 'foot'}: ${JSON.stringify([held.held, come.after.held, come.after.order === drawnWhole, dropped.given, dropped.said.slice(said.length)])}, ${movedBy(come)}`)
  }
  check('and a tile that is held still as an earlier step is lost, near the head or the foot of what is seen, stands where it did before that step, with the page where it was, and is let go with no order asked for', stills > 4 && unstill.length === 0, `${stills}: ${unstill.join(' | ')}`)
  // Done at the page's very end, before a step that costs the wall a row is
  // answered, or one that gave it a row and is refused, or never answered.
  for (const [handle, fate, rows] of [[COSTS, 'kept', 0], [GIVES, 'refused', -BY], [GIVES, 'lost', -BY]]) {
    await edit(40)
    await onlyShown()
    await give(40, { served: true })
    await tap(control(40, NEAR, PICK), middleInView)
    if (fate === 'kept') await tap(part(40, GIVES))
    await toEnd()
    const { height: high } = await look(40)
    await tap(part(40, handle))
    await turn(40)
    await toEnd()
    const { height: asked } = await look(40)
    const ending = await watched(40, async () => {
      await answer(fate)
      await answerAll('kept')
    })
    if (ending.after.isArranging || (byTouch && (asked === high || ending.rows !== rows)) || ending.before.top !== ending.before.end || !isStill(ending)) beneath.push(`${handle}, ${fate} after Done: ${JSON.stringify([high, asked])}, ${movedBy(ending)}`)
  }
  check('and one that comes under a tile in the hand, or after Done at the page\'s very end, moves the page by nothing, in any frame, and what is dropped is made of what is then given', beneath.length === 0, beneath.join(' | '))
  check('why a step was not kept is said once the tile in the hand is let go, with the server not reached for as long as it is not, and however much is kept after it, until its Retry makes that step again and leaves the others where they are', unsaid.length === 0, unsaid.join(' | '))
  // One that the server kept, though its answer was lost.
  await edit(40)
  await give(40, { served: true })
  await pick(ONE)
  await tap(part(40, 'arrange-first'))
  const { given: stepped } = await look(40)
  await answer('unheard')
  const unheard = await look(40)
  await answerAll('kept')
  const there = await look(40)
  check('and one that the server kept, though its answer was lost, is there once it is reached again, and nothing is said of it', unheard.refused !== null && unheard.given !== stepped && there.given === stepped && there.refused === null, JSON.stringify([unheard.refused, unheard.given, there.given, there.refused]))
  // A step that was not kept, and what it went past made last since, so that its
  // Retry takes it there too, out of sight.
  const lostSight = []
  for (const isDone of [false, true]) {
    await edit(40)
    await give(40, { served: true })
    await pick(ONE)
    const { given: before } = await look(40)
    await tap(part(40, 'arrange-later'))
    await answer('refused')
    await answerAll('kept')
    const next = before.split(',')[before.split(',').indexOf(ONE) + 1]
    await page.$eval(root(40), (stand, id) => stand.dispatchEvent(new CustomEvent('kit-give', { detail: (_, { dashboard }) => {
      const others = dashboard.state.panels.map((panel) => panel.id).filter((each) => each !== id)
      void dashboard.arrange([...others, id], id)
    } })), next)
    await settle()
    await answerAll('kept')
    if (isDone) await turn(40)
    const said = await look(40)
    await tap(`${part(40, 'dashboard-refused')} button`)
    const now = await look(40)
    if (!said.isClear(ONE) || said.given.endsWith(ONE) || !now.given.endsWith(`,${next},${ONE}`) || !now.isClear(ONE) || !now.spoken.endsWith(': 40 of 40') || now.picked !== (isDone ? null : ONE) || now.refused !== null) lostSight.push(`${isDone ? 'after Done' : 'arranged'}: ${JSON.stringify([said.given, now.given, now.isClear(ONE), now.spoken, now.picked, now.refused])}`)
    await answerAll('kept')
  }
  check('and a tile that its Retry takes out of sight is brought clear, heard where it stands and the one picked, and after Done brought clear and heard', lostSight.length === 0, lostSight.join(' | '))
  // A size that was not kept, asked for again as the page is arranged, where its
  // tile stands under the top by then, and after Done.
  const unsized = []
  const wallOf = ({ tiles }) => JSON.stringify(tiles.map(({ id, size, left, above, width, height }) => [id, size, ...[left, above, width, height].map(Math.round)]))
  for (const [fate, isDone] of [['refused', false], ['lost', false], ['refused', true], ['lost', true]]) {
    await edit(40)
    await give(40, { served: true })
    await pick(ONE)
    const before = await look(40)
    const sizeOf = ({ tiles }) => tiles.find(({ id }) => id === ONE).size
    const [was, wanted] = [sizeOf(before), sizeOf(before) === 'tall' ? 'wide' : 'tall']
    await tap(part(40, `arrange-${wanted}`))
    const asked = await look(40)
    const gone = await watched(40, () => answer(fate))
    await answerAll('kept')
    if (isDone) await turn(40)
    else await pick(OTHER)
    await page.$eval(part(40, 'view'), (view) => (view.scrollTop = view.scrollHeight))
    await settle()
    const said = await look(40)
    await tap(`${part(40, 'dashboard-refused')} button`)
    const again = await look(40)
    await answerAll('kept')
    const [end, { sizes }] = [await look(40), await ofServer()]
    const isBack = sizeOf(asked) === wanted && wallOf(gone.after) === wallOf(before) && isStill(gone) && gone.after.refused?.words === SILENT_SAVED[fate] && gone.after.picked === ONE
    const isMade = !said.isClear(ONE) && sizeOf(again) === wanted && again.isClear(ONE) && again.refused === null && again.spoken === before.spoken && again.picked === (isDone ? null : ONE) && wallOf(end) === wallOf(asked) && end.refused === null && sizes[ONE] === wanted
    if (!isBack || !isMade) unsized.push(`${fate}${isDone ? ', after Done' : ''}: ${JSON.stringify([was, wanted, isBack, isMade, sizeOf(asked), sizeOf(gone.after), gone.after.refused, sizeOf(again), again.isClear(ONE), again.picked, again.spoken, sizes[ONE], end.refused])}, ${movedBy(gone)}`)
  }
  check('a size that was not kept leaves its tile and every other as they were, with the page moved by nothing in any frame, and why; and its Retry makes it again, with that tile brought clear, the one picked but after Done, and nothing heard', unsized.length === 0, unsized.join(' | '))
  // A panel just shown, whose rows come under a tile in the hand.
  await edit(40)
  await give(40, { served: true })
  await pick(ID)
  await tap(part(40, 'arrange-hide'))
  await answerAll('kept')
  await press(`${part(40, 'not-shown')} [data-panel="${ID}"]`)
  await lift(40, SMALL, PICK)
  const isLoading = () => page.$(control(40, ID, '[data-testid=tile-loading]')).then(Boolean)
  const loading = [await isLoading()]
  const filled = await watched(40, () => answer('kept'))
  loading.push(await isLoading())
  check('and what a panel just shown holds comes with no tile moved, and none under the tile in the hand', loading.join() === 'true,false' && filled.before.held === SMALL && filled.after.held === SMALL && isStill(filled) && filled.before.order === filled.after.order && filled.before.tiles.every((tile, at) => samePlace(tile, filled.after.tiles[at])), `${JSON.stringify([loading, filled.before.held, filled.after.held, filled.before.order, filled.after.order])}, ${movedBy(filled)}`)
  await page.keyboard.press('Escape')
  await hand.up()
  await settle()
  check('over the App\'s own store, six fast presses on one control are six steps, later and then earlier ends where it began, and a second tile moved leaves the first where it was put, before the server has answered any', strayed.asked.length === 0, strayed.asked.join(' | '))
  check('and the answer to the first, which comes after the others were asked for, moves no tile and no page', strayed.late.length === 0, strayed.late.join(' | '))
  check('and once it has answered all, the server has the order that is drawn', strayed.kept.length === 0, strayed.kept.join(' | '))
  check('and what it refuses, or is not reached for, is as it was last kept, with why, and the page where it was', strayed.not.length === 0, strayed.not.join(' | '))

  // ----- What is said of all the tiles as they are arranged, which moves none.
  const isSilent = (stand, isSilent) => stand.dispatchEvent(new CustomEvent('kit-give', { detail: (stood) => (stood.panels = stood.panels.map((panel) => ({ ...panel, failure: isSilent ? 'unreachable' : null, unanswered: isSilent }))) }))
  const notice = () => page.$eval(root(12), (stand) => {
    const [notice, bar] = ['dashboard-notice', 'arrange-bar'].map((name) => stand.querySelector(`[data-testid=${name}]`)?.getBoundingClientRect())
    return notice && { top: notice.top, bottom: notice.bottom, isOverBar: bar ? notice.bottom <= bar.top : null }
  })
  const shifted = []
  const stays = async (what, act, isMeant) => {
    const { before, after, tops } = await watched(12, act)
    const now = await notice()
    if (after.wallAt !== before.wallAt || tops.length > 1 || !before.tiles.every((tile, at) => samePlace(tile, after.tiles[at])) || !isMeant(now, after)) shifted.push(`${what}: ${JSON.stringify([before.wallAt, after.wallAt, tops, now])}`)
  }
  await edit(12)
  await tap(control(12, ID, PICK))
  await stays('the server lost', () => page.$eval(root(12), isSilent, true), (now) => now?.isOverBar === true)
  await shoot(root(12), 'kit-dashboard-12-silent-arranged', { captureBeyondViewport: false })
  await stays('and reached again', () => page.$eval(root(12), isSilent, false), (now) => !now)
  await page.$eval(root(12), isSilent, true)
  await settle()
  await stays('Done, over one that came meanwhile', () => turn(12), (now, { isArranging, seen }) => !isArranging && now.top > seen.to / 2)
  await shoot(root(12), 'kit-dashboard-12-silent-after-done', { captureBeyondViewport: false })
  await stays('and reached again after it', () => page.$eval(root(12), isSilent, false), (now) => !now)
  const read = await bring(12)
  await page.$eval(root(12), isSilent, true)
  await settle()
  const noticed = await look(12)
  await stays('Edit, under a notice', () => turn(12), (now, { isArranging }) => isArranging && now.top > noticed.seen.to / 2)
  await stays('and Done', () => turn(12), (now, { isArranging }) => !isArranging && now.bottom <= noticed.tiles[0].y)
  await stays('Edit again', () => turn(12), (now, { isArranging }) => isArranging && now.top > noticed.seen.to / 2)
  await stays('reached again meanwhile', () => page.$eval(root(12), isSilent, false), (now) => !now)
  const { before: left, after: closed } = await watched(12, () => turn(12))
  await shoot(root(12), 'kit-dashboard-12-room-closed', { captureBeyondViewport: false })
  check('the room that a notice leaves over the tiles is there for as long as the page is arranged, and closed as Done is pressed, where the tiles are as if none had been', left.wallAt === noticed.wallAt && !closed.isArranging && closed.wallAt === read.wallAt && closed.tiles.every((tile, at) => samePlace(tile, read.tiles[at])), JSON.stringify([read.wallAt, noticed.wallAt, left.wallAt, closed.wallAt]))
  check('a notice stands at the foot while the page is arranged, over the bar, and stays there after Done where it came meanwhile, and over the tiles as it is read; and as it comes or goes at the foot, and as Edit begins under one and ends with it, no tile moves', shifted.length === 0 && noticed.wallAt > read.wallAt, JSON.stringify([read.wallAt, noticed.wallAt, ...shifted]))

  if (byTouch) {
    // The longest that there is of a change and of the server, over the bar, as
    // the page is scrolled, on small phones and on ones that lie down.
    const covered = []
    for (const [width, height] of [[375, 667], [320, 568], [844, 390], [667, 375]]) for (const size of ['100%', '200%']) {
      await inText(size)
      await edit(12)
      await windowOf(12, width, height)
      await tap(control(12, ID, PICK), nearTop)
      await give(12, { notKept: { of: 'panel', id: ID, title: 'Work queue', failure: 'failed' } })
      await page.$eval(root(12), isSilent, true)
      await page.$eval(root(12), (stand) => stand.scrollIntoView({ block: 'start' }))
      await page.$eval(part(12, 'view'), (view) => (view.scrollTop = 400))
      await settle()
      const { refused, bar } = await look(12)
      const count = await page.$$eval(`${root(12)} [role=alert]`, (alerts) => alerts.length)
      if (size === '200%') await shoot(root(12), `kit-dashboard-12-not-saved-at-${width}-by-${height}`, { captureBeyondViewport: false })
      await turn(12)
      const { isArranging } = await look(12)
      if (count !== 1 || bar === null || refused?.words !== 'Could not save the change. The server is not responding. As of today at 08:16.' || isArranging) covered.push(`${width} by ${height}, ${size}: ${JSON.stringify([count, refused, bar, isArranging])}`)
    }
    await inText('')
    await windowOf(12, mode.viewport.width, mode.viewport.height)
    await bring(12)
    check('a change that was not kept, and a server that is not reached, are said in one notice, over which Done is pressed on every phone, however small, turned or not, and in text of twice the size', covered.length === 0, covered.join(' | '))
  }

  // ----- What the page says once, and each control of it.
  const notices = []
  for (const [name, handle, words] of [
    ['missed', 'dashboard-notice', '4 panels could not be refreshed.'],
    ['unloaded', 'dashboard-notice', '2 panels could not be loaded.'],
    ['silent', 'dashboard-notice', 'The server is not responding. As of today at 07:56.'],
    ['asking', 'dashboard-notice', 'The server is not responding. As of today at 07:56.'],
    ['failed', 'dashboard-failed', 'Could not load the dashboard. The server is not responding.'],
  ]) {
    await bring(name)
    const [alerts, heard, isHeld, marks] = await page.$eval(root(name), (stand, handle) => [[...stand.querySelectorAll('[role=alert]')].map((each) => each.textContent), stand.querySelector(`[data-testid=${handle}] [role=status]`).textContent, Boolean(stand.querySelector(`[data-testid=${handle}] button[aria-disabled=true] [data-slot=spinner]`)), stand.querySelectorAll('[data-testid=tile-failed]').length], handle)
    await tap(`${part(name, handle)} button`)
    const { said } = await look(name)
    const isAsking = name === 'asking'
    if (alerts.join() !== words || heard !== (isAsking ? 'Refreshing…' : '') || isHeld !== isAsking || said !== (isAsking ? '' : 'retry') || marks !== (name === 'missed' ? 4 : name === 'unloaded' ? 2 : 0)) notices.push(`${name}: ${JSON.stringify([alerts, heard, isHeld, said, marks])}`)
  }
  check('each notice is one alert, over tiles that keep their marks, or that leave it all to the page where the server was not reached; its Retry says so, and is held with a spinner, and heard, while the dashboard is asked for again', notices.length === 0, notices.join(' | '))
  await bring(3, { arranging: true, notKept: { of: 'panel', id: 'gone', title: 'Trains', failure: 'unknown_panel' } })
  const saidOfGone = (handle) => page.$eval(part(3, handle), (notice) => [notice.querySelector('[role=alert]').textContent.replace(/[\u2068\u2069]/g, ''), notice.querySelectorAll('button').length])
  // The server alone, while that is not reached.
  await page.$eval(root(3), isSilent, true)
  await settle()
  const unread = await saidOfGone('dashboard-notice')
  await tap(`${part(3, 'dashboard-notice')} button`)
  const { said: asked } = await look(3)
  await shoot(root(3), 'kit-dashboard-3-gone-and-silent')
  await page.$eval(root(3), isSilent, false)
  await settle()
  const gone = await saidOfGone('dashboard-refused')
  await shoot(root(3), 'kit-dashboard-3-gone')
  await turn(3)
  const { said: noted } = await look(3)
  check('that a panel has gone is said by its title with no control, since nothing of it can be asked for again, and is noted as Done is pressed; and while the server is not reached that alone is said, whose Retry notes nothing', gone.join() === 'Trains is no longer on the dashboard.,0' && noted === `${asked} | done | noted` && unread.join() === 'The server is not responding. As of today at 08:16.,1' && asked.endsWith('retry'), JSON.stringify([unread, asked, gone, noted.slice(-60)]))
  await bring('reading')
  const shapes = await page.$eval(root('reading'), (stand) => {
    const list = stand.querySelector('[data-testid=dashboard-loading]')
    return { heard: [...stand.querySelectorAll('[role=status]')].map((each) => each.textContent).filter(Boolean).join(), columns: getComputedStyle(list).gridTemplateColumns.split(' ').length, high: [...new Set([...list.children].map((each) => each.offsetHeight))].join() }
  })
  const { columns } = await bring(12)
  check('while it is read, it is shapes in as many columns as the wall has, each as high as a small tile, and that it is loading is heard', shapes.heard === 'Loading…' && shapes.columns === columns && shapes.high === String(highOf(2, grid)), JSON.stringify([shapes, columns]))
  // And then its tiles, which stand from the first at their places.
  await bring('reading')
  const flown = await page.$eval(root('reading'), firstDrawn, root(12))
  check('and as that becomes tiles, none of them flies in', flown.tiles === 12 && flown.gliding === 0 && flown.places === 1, JSON.stringify(flown))
  await bring('fixed')
  const fixed = []
  if (byTouch) {
    await lift('fixed', ID, TITLE, LONG)
    fixed.push((await look('fixed')).held)
    await letGo('fixed')
  }
  const offered = await page.$eval(root('fixed'), (stand) => stand.querySelectorAll('[data-testid=dashboard-edit]').length)
  check('where arranging is not offered, there is no Edit, and nothing lifts a tile', offered === 0 && fixed.every((held) => held === null), JSON.stringify([offered, fixed]))
  if (!byTouch) {
    await bring(12)
    const at = await page.$eval(control(12, '3', TITLE), middle)
    await hand.down(at.x, at.y)
    await hand.to(at.x + 200, at.y + 60, 8)
    const { held } = await look(12)
    await letGo(12)
    check('while the page is read, a mouse lifts nothing', held === null, held)
  }

  // ----- What is read over what: from pixels.
  await bring(12)
  await edit('refused')
  await edit('none')
  const { words, marks, problems: faint } = await lowestOf(page, [part(12, 'dashboard-top'), `${root('none')} [data-testid=dashboard-empty]`, part('none', 'not-shown'), part('missed', 'dashboard-notice'), part('asking', 'dashboard-notice'), part('failed', 'dashboard-failed'), part('refused', 'dashboard-refused')])
  check('the top, what is said once and what is not shown hold 4.5 to 1 in their words and 3 to 1 in their marks', faint.length === 0, faint.join(' | '))
  await edit(40)
  const { end } = await look(40)
  await tap(control(40, ID, PICK))
  const over = []
  let lowest = Infinity
  for (const handle of ['arrange-bar', 'dashboard-top']) {
    await page.$eval(part(40, 'view'), (view) => (view.scrollTop = 90))
    await settle()
    const inks = await inksOff(page, part(40, handle))
    for (let top = 90; top <= end; top += 90) {
      await page.$eval(part(40, 'view'), (view, top) => (view.scrollTop = top), top)
      for (const { name, ratio, held } of await leastUnder(page, inks)) {
        lowest = Math.min(lowest, ratio / held)
        if (!(ratio >= held)) over.push(`${name} ${ratio.toFixed(2)} at ${top}`)
      }
    }
    await inksBack(page, part(40, handle))
  }
  check('and so do the bar and the top\'s control over every tile that passes beneath them', over.length === 0, over.slice(0, 8).join(' | '))
  console.log(`  ${mode.name}: the least contrast on the page, of words ${words.toFixed(2)}, of marks ${marks.toFixed(2)}; and on the bar, ${lowest.toFixed(2)} times what is asked`)

  // ----- With less motion asked for.
  const features = (...more) => page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: mode.scheme }, ...more])
  await bring(12)
  await features({ name: 'prefers-reduced-motion', value: 'reduce' })
  const moving = []
  for (const act of [() => turn(12, () => byScript(12)), () => page.$eval(control(12, ID, PICK), (button) => button.click()), () => page.$eval(part(12, 'arrange-later'), (button) => button.click()), () => page.$eval(part(12, 'arrange-tall'), (button) => button.click()), () => lift(12, '3', PICK), () => hand.up(), () => turn(12, () => byScript(12))]) {
    await act()
    moving.push(await page.$eval(root(12), (stand) => stand.getAnimations({ subtree: true }).filter(({ playState }) => playState === 'running').length))
    await wait(60)
  }
  await features()
  check('with less motion asked for, nothing on the page glides, grows or fades', moving.every((count) => count === 0), moving.join())

  // ----- The work of one frame at forty, with nothing else on the page, as the
  // App would have it.
  const alone = (isAlone) => page.$eval(root(40), (stand, isAlone) => {
    for (const other of stand.parentElement.children) if (other !== stand) other.hidden = isAlone
  }, isAlone)
  await alone(true)
  await edit(40, 200)
  const { tiles: all, seen } = await look(40)
  const near = all.filter(({ y }) => y + 30 > seen.from + EDGE && y + 30 < seen.to - EDGE)
  const [first] = near
  const slow = await page.createCDPSession()
  await slow.send('Emulation.setCPUThrottlingRate', { rate: 4 })
  await hand.lift(first.x + 40, first.y + 30)
  await wait(400)
  await page.evaluate(timeFrames, `${root(40)} [data-slot=wall]`)
  for (let time = 0; time < 2; time += 1) for (const other of [near.at(-1), first, near.at(-2), near[1], near.at(-1), first]) await hand.to(other.x + 40, other.y + 30, 16)
  const cost = await page.evaluate(() => window.wallTimes.stop())
  await slow.send('Emulation.setCPUThrottlingRate', { rate: 1 })
  await slow.detach()
  await page.keyboard.press('Escape')
  await hand.up()
  await alone(false)
  await settle()
  check('at 40 real tiles the work of a frame of a drag was measured, in frames that only moved one and in frames that gave it another place', cost.moved.frames > 20 && cost.placed.frames > 2, JSON.stringify(cost))
  console.log(`  ${mode.name}: at 40 real tiles, ${timesSaid(cost)}`)
}

// What is wrong with how high tiles stand on the rows of `grid`: each is by
// itself as high as its own rows, whatever it holds, and fills its place, which
// may have more rows than that, to close a hole.
function fitting(tiles, grid) {
  const problems = []
  const high = (rows) => highOf(rows, grid)
  for (const { id, height, own, filled, rows, told } of tiles) {
    if (Math.abs(filled - height) > 0.5) problems.push(`${id} is ${filled} high in a place of ${height}`)
    if (Math.abs(own - high(told)) > 0.5 || rows < told) problems.push(`${id} is ${own} high by itself, of ${told} rows, and has ${rows}`)
    if (Math.abs(height - high(rows)) > 0.5) problems.push(`${id} is ${height} high, where its ${rows} rows are ${high(rows)}`)
  }
  return problems
}

// These run in the page. Gives the theme's tokens other values, or, by "",
// their own again.
function theme(tokens) {
  for (const [name, value] of Object.entries(tokens)) document.documentElement.style.setProperty(name, value)
}

// Gives each tile of a page the number of its panel, or takes it away again.
function numbered(root, isNumbered) {
  for (const tile of root.querySelectorAll('[data-testid=panel-tile]')) {
    if (isNumbered) tile.dataset.panel = tile.closest('[data-testid=dashboard-tile]').dataset.panel
    else delete tile.dataset.panel
  }
}

// What of a page that is arranged passes a side; every control of it that is
// smaller than a target, of which what a tile holds is none meanwhile; and a
// title in the bar with no room for a word, by three widths of its letters.
function arrangedNow(root) {
  const small = [...root.querySelectorAll('button')].filter((button) => !button.closest('[inert]') && !window.e2e.unseen(button)).map((button) => [button, button.getBoundingClientRect()]).filter(([, { width, height }]) => width < 43.5 || height < 43.5)
  const title = root.querySelector('[data-testid=arrange-bar] p')
  const isCut = title.clientWidth < 3 * parseFloat(getComputedStyle(title).fontSize)
  return [...(isCut ? [`the bar's title has ${title.clientWidth}`] : []), ...small.map(([button, { width, height }]) => `a control of ${width} by ${height}: ${button.getAttribute('aria-label')}`), ...window.e2e.pastTheSide(root.querySelectorAll('*'))]
}

// The title in the top: what it says, how wide it is and how wide what it says
// is, and how far the middle of its words is from the top's; how high the top is;
// and how far under it the first tile stands.
function titleNow(root) {
  const title = root.querySelector('[data-testid=dashboard-title]')
  const words = document.createRange()
  words.selectNodeContents(title)
  const middleOf = ({ left, width }) => left + width / 2
  const top = title.closest('header').getBoundingClientRect()
  return {
    says: title.textContent,
    room: title.clientWidth,
    takes: title.scrollWidth,
    aside: Math.abs(middleOf(words.getBoundingClientRect()) - middleOf(top)),
    top: top.height,
    under: root.querySelector('[data-slot=wall-item]').getBoundingClientRect().top - top.bottom,
  }
}

// What has the focus: the panel it is about, its handle, its name, whether it
// is shown as off, whether it stands in the bar, and whether it is seen to have
// it.
function focusNow() {
  const at = document.activeElement
  return {
    panel: at.closest('[data-panel]')?.dataset.panel ?? null,
    handle: at.dataset.testid ?? null,
    name: at === document.body ? null : at.getAttribute('aria-label') ?? at.textContent.trim().slice(0, 40),
    isOff: at.getAttribute('aria-disabled') === 'true',
    isInBar: at.closest('[data-testid=arrange-bar]') !== null,
    isRinged: at.matches(':focus-visible'),
  }
}

// The page as it stands: its tiles, in the order they are written, each with
// its place, how many rows that is and how many are its own, and how high it is
// by itself; the height of a row and the gap, as the wall has them; the one in
// the hand, with how many controls it holds and those of them that would
// answer; the one picked; where the wall stands, and the bar where it is seen,
// and from where down all that stands at the foot is; between what the page is
// seen; where it is scrolled to, and how far it can be; what has the focus; what
// the page was given, and the last order it asked for; what it and its top said;
// and what a screen reader heard of a tile.
function pageNow(root) {
  const at = (name) => root.querySelector(`[data-testid=${name}]`)
  const boxOf = (element) => {
    const { x, y, width, height, top, bottom } = element.getBoundingClientRect()
    return { x, y, width, height, top, bottom }
  }
  const view = at('view')
  const wall = root.querySelector('[data-slot=wall]')
  const corner = wall?.getBoundingClientRect()
  const idOf = (item) => item.querySelector('[data-panel]').dataset.panel
  const own = (item) => {
    item.style.alignSelf = 'start'
    const height = item.offsetHeight
    item.style.alignSelf = ''
    return height
  }
  const tiles = [...wall?.children ?? []].map((item) => {
    const tile = item.querySelector('[data-testid=panel-tile]')
    const { x, y, width, height } = item.getBoundingClientRect()
    return { id: idOf(item), x, y, width, height, left: x - corner.x, above: y - corner.y, rows: Number(/span (\d+)/.exec(item.style.gridArea)[1]), told: Number(tile.style.getPropertyValue('--rows')), own: own(item), filled: tile.offsetHeight, size: tile.dataset.size }
  })
  const held = wall?.querySelector('[data-slot=wall-place]')?.parentElement
  const controls = [...held?.querySelectorAll('button') ?? []]
  const answers = (element) => {
    const { x, y, width, height } = element.getBoundingClientRect()
    return !element.closest('[inert]') || element.contains(document.elementFromPoint(x + width / 2, y + height / 2))
  }
  const [bar, refused] = [at('arrange-bar'), at('dashboard-refused')]
  const foot = at('dashboard-foot')?.firstElementChild
  let given = []
  root.dispatchEvent(new CustomEvent('kit-give', { detail: (stood, server) => (given = (server?.dashboard.state ?? stood).panels.map(({ id, shown }) => ({ id, shown }))) }))
  const { said } = root.dataset
  return {
    tiles,
    order: tiles.map(({ id }) => id).join(),
    given: given.filter(({ shown }) => shown).map(({ id }) => id).join(),
    asked: said.split(' | ').findLast((each) => each.startsWith('arrange '))?.slice('arrange '.length).split(',') ?? [],
    // Where the wall stands on the page, however that is scrolled.
    wallAt: corner && corner.y + view.scrollTop,
    width: corner?.width,
    height: corner?.height,
    columns: wall && getComputedStyle(wall).gridTemplateColumns.split(' ').length,
    grid: wall && `${getComputedStyle(wall).gridAutoRows} ${getComputedStyle(wall).rowGap}`,
    held: held ? idOf(held) : null,
    controls: controls.length,
    answering: controls.filter(answers).map((element) => element.getAttribute('aria-label')),
    isArranging: at('dashboard-edit')?.textContent === 'Done',
    picked: wall?.querySelector('[aria-pressed=true]')?.closest('[data-panel]').dataset.panel ?? null,
    bar: bar && !window.e2e.unseen(bar) ? boxOf(bar) : null,
    foot: foot && !window.e2e.unseen(foot) ? foot.getBoundingClientRect().top : null,
    refused: refused && !window.e2e.unseen(refused) ? { words: refused.querySelector('[role=alert]').textContent, ...boxOf(refused) } : null,
    seen: { from: at('dashboard-top').closest('header').getBoundingClientRect().bottom, to: view.getBoundingClientRect().bottom },
    top: view.scrollTop,
    end: view.scrollHeight - view.clientHeight,
    said,
    spoken: at('dashboard-said').textContent.replace(/[\u2068\u2069]/g, ''),
  }
}

// The middle of what is found, or a point by its upper edge or its foot; and
// its middle once the view it is in is scrolled so that it stands midway in
// what is seen there.
function middle(element) {
  const { x, y, width, height } = element.getBoundingClientRect()
  return { x: x + width / 2, y: y + height / 2 }
}
function nearTop(element) {
  const { x, y, width } = element.getBoundingClientRect()
  return { x: x + width / 2, y: y + 12 }
}
function nearFoot(element) {
  const { x, bottom, width } = element.getBoundingClientRect()
  return { x: x + width / 2, y: bottom - 12 }
}
function middleInView(element) {
  const view = element.closest('[data-testid=view]')
  const box = view.getBoundingClientRect()
  const at = () => {
    const { x, y, width, height } = element.getBoundingClientRect()
    return { x: x + width / 2, y: y + height / 2 }
  }
  view.scrollTop += at().y - (box.top + parseFloat(getComputedStyle(view).scrollPaddingTop) + box.bottom) / 2
  return at()
}

// Gives a page that was being read the panels of another, and reads in each of
// the first frames how many tiles there are, how many of them glide, and in how
// many ways they were seen to stand.
async function firstDrawn(root, other) {
  let given = null
  document.querySelector(other).dispatchEvent(new CustomEvent('kit-give', { detail: ({ panels }) => (given = panels.filter(({ shown }) => shown)) }))
  root.dispatchEvent(new CustomEvent('kit-give', { detail: (stood) => Object.assign(stood, { phase: 'shown', panels: given }) }))
  const found = { tiles: 0, gliding: 0, places: new Set() }
  for (let frame = 0; frame < 30; frame += 1) {
    await new Promise((resolve) => requestAnimationFrame(resolve))
    const items = [...root.querySelectorAll('[data-slot=wall-item]')]
    if (!items.length) continue
    found.tiles = items.length
    found.gliding += items.filter((item) => item.getAnimations().length).length
    found.places.add(items.map((item) => Object.values(item.getBoundingClientRect().toJSON()).map(Math.round)).join())
    // As the clock's next reading gives the same panels anew.
    if (frame === 10) root.dispatchEvent(new CustomEvent('kit-give', { detail: (stood) => (stood.panels = [...stood.panels]) }))
  }
  return { ...found, places: found.places.size }
}

// How much of the page's foot has nothing in it, above the room of the bar.
function emptyAtFoot(root) {
  const foot = root.querySelector('[data-testid=dashboard-foot]')
  const last = root.querySelector('[data-testid=not-shown]') ?? root.querySelector('[data-slot=wall]')
  return root.querySelector('[data-testid=dashboard]').getBoundingClientRect().bottom - last.getBoundingClientRect().bottom - foot.offsetHeight
}

// Reads, in each frame, where a view is scrolled to, as every place that was
// seen.
function watchPage(view) {
  const tops = new Set()
  let id = 0
  const read = () => {
    tops.add(view.scrollTop)
    id = requestAnimationFrame(read)
  }
  read()
  window.pageWatch = { stop: () => {
    cancelAnimationFrame(id)
    return [...tops]
  } }
}
