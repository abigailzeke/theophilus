// The kit's wall, kit/pages/wall.vue, driven by e2e/kit.mjs in each of its
// modes: three, twelve and forty boxes, each wall in a view that scrolls
// beneath a top of 60 points. At every width of a phone and of a laptop the
// boxes stand with no hole between them and none over another, each as high as
// its rows whatever it holds, written in the order they are read in, and
// nothing passes the side.
//
// A box is carried on the phones by real touch events and on the laptops by
// the mouse. A finger that moves at once scrolls, and one that rests lifts;
// the page is still under a box that is carried, wherever it was scrolled
// to, and though what stands under the wall goes up and down with it; it
// moves near the foot and just below the top, never past its own end, but not
// under a box that is lifted there and held still; in every frame the box is
// under the finger; each of a dozen drops lands where the dashes were; one let
// go stays over the others until it is home; one brought back to its own place
// leaves the order as it was; Escape, and a gesture the system takes, put it
// back; what lifted a box presses nothing; and under reduced motion nothing
// glides. By single presses a box goes later, earlier and first, and keeps the
// focus where it has it. And what had the focus in a box that is carried, which
// is inert there, has it again once the box is let go or put back, and a press
// on it then is one.
//
// Last, the work of one frame of a drag at forty is measured with the
// processor slowed four times, and said.

import { WIDTHS, gridOf, handOf, highOf, least, samePlace, standing, wait } from './wall-look.mjs'

const COUNTS = [3, 12, 40]
// The view's top, and the edge a finger moves the page by.
const TOP = 60
const EDGE = 72
// How far beside its own place a box is let go, in gaps between two: over its
// neighbours, and nearer to that place than to any other.
const ASIDE = 2.5
// How long a finger rests to lift, while the wall is read.
const LONG = 500
// How a picture is taken of a box in the hand: within the window. For one that
// may go past it Chrome lays the page out again, and for that moment the
// finger is over another part of the view, whose edge moves the page.
const HELD = { captureBeyondViewport: false }

export default async function wall(kit) {
  const { page, mode, check, state, press, settle, shoot, section } = kit
  const byTouch = mode.viewport.hasTouch
  const { row, gap } = await gridOf(page)
  const root = (count) => state(`wall-${count}`)
  const part = (count, name) => `${root(count)} [data-testid=${name}]`
  const look = (count) => page.$eval(root(count), wallNow)
  // Brings a wall's view into the window, scrolled to `top`, and gives its
  // upper and lower edge, and those between which a finger moves nothing.
  const show = async (count, top = 0) => {
    await page.$eval(part(count, 'view'), (view, top) => {
      view.parentElement.scrollIntoView({ block: 'center' })
      view.scrollTop = top
    }, top)
    return page.$eval(part(count, 'view'), edges, TOP, EDGE)
  }
  // The same, with a box at the head of what is clear of both edges, or as
  // near it as the wall goes; and the box.
  const bring = async (count, id) => {
    await show(count)
    const { above } = (await look(count)).boxes.find((each) => each.id === id)
    await show(count, above - EDGE)
    await settle()
    return (await look(count)).boxes.find((each) => each.id === id)
  }
  // The boxes a finger can hold by their upper left without moving the page,
  // and where that finger brings one over the middle of another.
  const GRIP = [40, 30]
  const holdable = (boxes, clear) => boxes.filter((each) => each.y + GRIP[1] > clear.from && each.y + GRIP[1] < clear.to)
  const over = (one, other, clear) => [other.x + (other.width - one.width) / 2 + GRIP[0], Math.max(clear.from + 1, Math.min(clear.to - 1, other.y + (other.height - one.height) / 2 + GRIP[1]))]
  const hand = await handOf(page, byTouch)
  const { lift } = hand
  // Whether a view scrolled to `top` is still there, or at its end, where the
  // wall is shorter now than that.
  const isStill = (now, top) => least(now.top, Math.min(top, Math.max(0, now.end)))
  // Waits until a view that moves under what is carried has come to a stop.
  const stopped = async (count) => {
    let [was, now] = [null, await look(count)]
    while (now.top !== was?.top) {
      await wait(200)
      ;[was, now] = [now, await look(count)]
    }
    return now
  }
  const arrange = async (count) => {
    if (await page.$eval(part(count, 'arrange'), (button) => button.getAttribute('aria-pressed') === 'false')) await press(part(count, 'arrange'))
  }

  // The walls, as they stand at each width.
  for (const width of WIDTHS[byTouch ? 'phone' : 'laptop']) {
    await page.setViewport({ ...mode.viewport, width })
    await settle()
    const problems = []
    for (const count of COUNTS) {
      const { boxes, width: room, columns, drawn } = await look(count)
      problems.push(...standing(boxes, room, columns, gap).map((problem) => `${count}: ${problem}`))
      problems.push(...boxes.filter((each) => !least(each.height, highOf(each.rows, { row, gap }))).map(({ id, height, rows }) => `${count}: ${id} is ${height} high, of ${rows} rows`))
      if (boxes.length !== count) problems.push(`${count}: ${boxes.length} boxes`)
      if (boxes.map(({ id }) => id).join() !== drawn) problems.push(`${count}: written ${boxes.map(({ id }) => id)}, and said to be drawn ${drawn}`)
    }
    problems.push(...await page.$eval(section, (element) => [...window.e2e.pastTheSide(element.querySelectorAll('*')), ...window.e2e.controls(element).problems, ...(document.documentElement.scrollWidth > window.innerWidth ? [`the page is ${document.documentElement.scrollWidth} wide`] : [])]))
    check(`at ${width}, 3, 12 and 40 boxes stand with no hole, none over another, each as high as its rows, written as they are read, and nothing passes the side`, problems.length === 0, problems.join(' | '))
  }
  await page.setViewport(mode.viewport)
  await settle()

  // What a box holds, made higher than its rows, moves no other.
  const { boxes: stood } = await look(12)
  await page.$eval(`${root(12)} a`, (link) => (link.style.marginBottom = '400px'))
  await settle()
  const { boxes: stand } = await look(12)
  await page.$eval(`${root(12)} a`, (link) => link.style.removeProperty('margin-bottom'))
  check('a box that holds more than its rows have room for moves none, and no row is higher for it', stand.every((each, at) => samePlace(each, stood[at])), JSON.stringify(stand.filter((each, at) => !samePlace(each, stood[at]))))

  // As it is read: a finger that moves at once scrolls, one that rests lifts
  // after half a second, a press is the box's own, and a mouse lifts nothing.
  const view = await show(12)
  const middle = { x: view.left + 100, y: (view.top + view.bottom) / 2 }
  const first = await look(12)
  if (byTouch) {
    await hand.down(middle.x, middle.y + 160)
    await hand.to(middle.x, middle.y - 140, 10)
    await hand.up()
    await wait(400)
    const swiped = await look(12)
    check('a finger that moves at once scrolls, and lifts and picks nothing', swiped.top > 150 && swiped.said === 'nothing' && swiped.picked === null, JSON.stringify({ top: swiped.top, said: swiped.said, picked: swiped.picked }))
    const at = await bring(12, '3')
    await hand.down(at.x + 40, at.y + 40)
    await wait(LONG - 120)
    const before = await look(12)
    await wait(240)
    const after = await look(12)
    await hand.up()
    await settle()
    const end = await look(12)
    check('a finger that rests half a second lifts a box, and not before, and let go there it goes back and is not picked', before.held === 'none' && after.held === '3' && end.held === 'none' && end.drawn === first.drawn && end.picked === null, JSON.stringify([before.held, after.held, end.held, end.drawn, end.picked]))
  } else {
    const at = await bring(12, '3')
    await hand.down(at.x + 40, at.y + 40)
    await hand.to(at.x + 240, at.y + 90, 10)
    const over = await look(12)
    await hand.up()
    await settle()
    check('while the wall is read, a mouse lifts nothing', over.held === 'none' && over.said === 'nothing' && (await look(12)).drawn === first.drawn, over.said)
  }
  await press(`${root(12)} [aria-label="Box 4"]`)
  check('a press is the box\'s own', (await look(12)).picked === '4', (await look(12)).picked)

  // Carried, while it is arranged.
  await arrange(12)
  const from = await bring(12, '3')
  const { top: scrolled } = await look(12)
  await lift(from.x + 40, from.y + 40)
  await settle()
  const lifted = await look(12)
  await shoot(`${root(12)} > div`, 'kit-wall-12-lifted', HELD)
  check('lifted, a box grows a little and stands over the others, in the theme\'s shadow, with its place marked under it, and the others are where they were', lifted.held === '3' && least(lifted.part.width, from.width * 1.03) && lifted.look.shadow && lifted.look.dashes === 'dashed' && lifted.look.over === 3 && least(lifted.place.x, from.x) && least(lifted.place.y, from.y) && lifted.drawn === first.drawn, JSON.stringify({ held: lifted.held, part: lifted.part, look: lifted.look, place: lifted.place, from, drawn: lifted.drawn }))
  await page.$eval(root(12), watchFrames)
  // Over one box and another, and never past the wall's own edge.
  const clear = await page.$eval(part(12, 'view'), edges, TOP, EDGE)
  const others = holdable(lifted.boxes, clear).filter(({ id }) => id !== '3')
  for (const other of [others.at(-1), others[0], from, others.at(-1)]) await hand.to(...over(from, other, clear), 18)
  await wait(80)
  const { frames, furthest } = await page.evaluate(() => window.wallFrames.stop())
  await settle()
  const moved = await look(12)
  await shoot(`${root(12)} > div`, 'kit-wall-12-moving', HELD)
  check('carried, it is under the finger in every frame, whatever place it takes', frames > 20 && furthest < 1.5 && moved.drawn !== first.drawn, JSON.stringify({ frames, furthest, drawn: moved.drawn }))
  check('on a page that is still, and it says each order it would make', /^carried /.test(moved.said) && isStill(moved, scrolled), JSON.stringify({ said: moved.said, top: [scrolled, moved.top], end: moved.end }))
  await hand.up()
  await settle()
  const dropped = await look(12)
  await shoot(`${root(12)} > div`, 'kit-wall-12-dropped')
  check('dropped, it lands where the dashes were, says the order, and is not pressed', dropped.held === 'none' && dropped.drawn === moved.drawn && dropped.said === moved.said.replace('carried', 'dropped') && dropped.picked === '4' && samePlace(dropped.boxes.find(({ id }) => id === '3'), moved.place), JSON.stringify({ said: dropped.said, drawn: dropped.drawn, picked: dropped.picked }))

  // Away from its place, over the furthest box it can reach.
  const away = async () => {
    const at = await bring(12, '4')
    const clear = await page.$eval(part(12, 'view'), edges, TOP, EDGE)
    const far = (each) => Math.hypot(each.x - at.x, each.y - at.y)
    const [other] = holdable((await look(12)).boxes, clear).toSorted((a, b) => far(b) - far(a))
    await lift(at.x + 40, at.y + 40)
    await hand.to(...over(at, other, clear), 12)
    await wait(120)
    return at
  }
  const own = await away()
  const out = await look(12)
  await hand.to(own.x + 40, own.y + 40, 12)
  await wait(120)
  await hand.up()
  await settle()
  const home = await look(12)
  check('carried over others and home again, it says the very order it was taken from', out.drawn !== dropped.drawn && home.said === dropped.said && home.drawn === dropped.drawn, JSON.stringify([dropped.said, out.said, home.said]))

  // Escape, and a gesture the system takes.
  const at = await away()
  const gone = await look(12)
  await page.keyboard.press('Escape')
  await settle()
  const back = await look(12)
  await hand.to(at.x + 40, at.y + 40, 4)
  await hand.up()
  await wait(120)
  const after = await look(12)
  check('Escape puts it back, and the finger or the mouse that still holds then drops and presses nothing', gone.drawn !== dropped.drawn && back.drawn === dropped.drawn && back.said === 'put back' && after.said === 'put back' && after.drawn === dropped.drawn && after.picked === '4', JSON.stringify([gone.drawn, back.drawn, after.said, after.picked]))
  if (byTouch) {
    // What the finger set scrolling after Escape is let run out.
    await wait(1200)
    await away()
    const taken = await look(12)
    await hand.cancel()
    await settle()
    const put = await look(12)
    check('a gesture the system takes puts it back', taken.drawn !== dropped.drawn && put.drawn === dropped.drawn && put.said === 'put back', JSON.stringify([taken.drawn, put.drawn, put.said]))
  } else {
    // What the browser would drag by itself.
    const link = await page.$eval(`${root(12)} a`, (element) => {
      element.scrollIntoView({ block: 'center' })
      const { x, y, width, height } = element.getBoundingClientRect()
      return { x: x + width / 2, y: y + height / 2 }
    })
    await hand.down(link.x, link.y)
    await hand.to(link.x + 120, link.y + 40, 12)
    await wait(80)
    const pulled = await look(12)
    await hand.up()
    await settle()
    check('a mouse that pulls a link in a box carries the box', pulled.held === '1' && /^dropped/.test((await look(12)).said), JSON.stringify([pulled.held, (await look(12)).said]))
  }

  // Let go beside its place, over a neighbour.
  const beside = await bring(12, '4')
  await lift(beside.x + 40, beside.y + 40)
  await hand.to(beside.x + 40 + ASIDE * gap, beside.y + 40 + ASIDE * gap, 8)
  await wait(80)
  await page.$eval(root(12), watchDrop)
  await hand.up()
  await settle()
  const drop = await page.evaluate(() => window.wallDrop)
  check('let go over a neighbour, it stays over it until it is home', drop.over > 2 && drop.under === 0, JSON.stringify(drop))

  // A dozen drops, from one place to another, at twelve and at forty.
  await arrange(40)
  for (const count of [12, 40]) {
    const missed = []
    let changed = 0
    for (let time = 0; time < 6; time += 1) {
      const { end } = await look(count)
      const clear = await show(count, Math.max(0, Math.min(time * 150, end - 2 * EDGE)))
      await settle()
      const now = await look(count)
      const seen = holdable(now.boxes, clear)
      const one = seen[time % seen.length]
      const far = (each) => Math.hypot(each.x - one.x, each.y - one.y)
      const other = seen.toSorted((a, b) => far(b) - far(a))[time % 2]
      await lift(one.x + GRIP[0], one.y + GRIP[1])
      await hand.to(...over(one, other, clear), 14)
      await wait(120)
      const marked = await look(count)
      await hand.up()
      await settle()
      const then = await look(count)
      if (then.drawn !== now.drawn) changed += 1
      const landed = then.boxes.find(({ id }) => id === one.id)
      if (!marked.place || !samePlace(landed, marked.place) || then.drawn !== marked.drawn || !isStill(then, now.top)) missed.push(`${one.id}: ${JSON.stringify({ landed, marked: marked.place, top: [now.top, then.top] })}`)
      missed.push(...standing(then.boxes, then.width, then.columns, gap))
    }
    check(`at ${count}, each of six drops lands where the dashes were, on a page that is still, and leaves no hole`, missed.length === 0 && changed >= 4, `${changed} changed; ${missed.join(' | ')}`)
  }

  // Near the end of the page, where the browser sees what stands under the
  // wall, which goes up and down as the wall has fewer rows and more; and by
  // more than a row from that end, which no page can be past.
  const last = await show(40, (await look(40)).end - 1.5 * (row + gap))
  await settle()
  const ending = holdable((await look(40)).boxes, last)
  await page.$eval(part(40, 'view'), watchPage)
  for (const one of ending) {
    await lift(one.x + GRIP[0], one.y + GRIP[1])
    for (const other of ending) await hand.to(...over(one, other, last), 6)
    await page.keyboard.press('Escape')
    await hand.up()
    await settle()
  }
  const { tops, heights, anchors } = await page.evaluate(() => window.wallPage.stop())
  check('on a page scrolled to what stands under the wall, that is still under a box that is carried and put back, though the wall has a row fewer and then as many again; and only while one is held is the browser kept from moving it', heights.length > 1 && tops.length === 1 && anchors.before === 'auto' && anchors.held === 'none' && anchors.after === 'auto', JSON.stringify({ tops, heights, anchors }))

  // Near the edges.
  const START = 200
  const frame = await show(40, START)
  await settle()
  const [inside] = holdable((await look(40)).boxes, frame)
  await lift(inside.x + 40, inside.y + 30)
  await hand.to(inside.x + 40, frame.from + 6, 10)
  await wait(200)
  const near = (await look(40)).top
  await hand.to(inside.x + 40, frame.from - 24, 3)
  await wait(200)
  const up = (await look(40)).top
  await hand.to(inside.x + 40, frame.bottom - 6, 16)
  const foot = await stopped(40)
  await shoot(`${root(40)} > div`, 'kit-wall-40-at-the-foot', HELD)
  check('the page is still until the finger is near an edge, which begins just below the top, and at the foot moves to its end and never past it', near === START && up < START && foot.top > START && foot.top <= foot.end + 0.5 && foot.top > foot.end - 1.5, JSON.stringify({ near, up, foot: foot.top, end: foot.end }))
  check('carried to the end of the wall, it takes a place with nothing under it', foot.place.above + foot.place.height > foot.height - row - gap - 1, JSON.stringify([foot.place, foot.height, foot.drawn]))
  await hand.to(inside.x + 40, frame.top + TOP + 4, 16)
  const head = await stopped(40)
  check('and below the top the page moves back to its start', head.top === 0, head.top)
  await page.keyboard.press('Escape')
  await hand.up()
  await settle()

  // Lifted there and held still for a second; and carried from there, and back
  // to it.
  const run = []
  for (const [where, down] of [['foot', 1], ['head', -1]]) {
    const at = await show(40, START)
    await settle()
    const { boxes, drawn } = await look(40)
    const y = down > 0 ? at.bottom - 24 : at.top + TOP + 24
    const one = boxes.find((each) => each.y < y - 8 && each.y + each.height > y + 8)
    await lift(one.x + 40, y)
    await wait(1000)
    const still = await look(40)
    await hand.up()
    await settle()
    const left = await look(40)
    await lift(one.x + 40, y)
    await hand.to(one.x + 40, y - down * EDGE, 8)
    await hand.to(one.x + 40, y, 8)
    await wait(200)
    const { top } = await look(40)
    await page.keyboard.press('Escape')
    await hand.up()
    await settle()
    if (still.held !== one.id || still.top !== START || left.top !== START || left.drawn !== drawn || (top - START) * down < 20) run.push(`${where}: ${JSON.stringify([one.id, still.held, still.top, left.top, left.drawn === drawn, top])}`)
  }
  check('a box lifted near an edge and held still for a second moves nothing, and let go it is where it was; carried from there and back, it moves the page', run.length === 0, run.join(' | '))

  // By single presses.
  await show(12)
  const pressed = async (name) => {
    await press(part(12, name))
    return (await look(12)).drawn.split(',').indexOf('4')
  }
  const steps = [(await look(12)).drawn.split(',').indexOf('4')]
  for (const name of ['later', 'later', 'earlier', 'first', 'earlier']) steps.push(await pressed(name))
  check('by single presses a box goes later, earlier and first, and no earlier than that', steps[1] > steps[0] && steps[2] > steps[1] && steps[3] < steps[2] && steps[4] === 0 && steps[5] === 0, steps.join())

  // The same with the focus on the box, as by a keyboard.
  await page.$eval(`${root(12)} [aria-label="Box 4"]`, (button) => button.focus({ preventScroll: true }))
  const kept = []
  for (const name of ['later', 'later', 'earlier', 'first']) {
    const { drawn: before, top } = await look(12)
    await page.$eval(part(12, name), (button) => button.click())
    await settle()
    const now = await look(12)
    kept.push({ name, moved: now.drawn !== before, still: now.top === top, focus: await page.evaluate(() => document.activeElement.getAttribute('aria-label')) })
  }
  check('a box that has the focus keeps it through every step, on a page that is still', kept.every(({ moved, still, focus }) => moved && still && focus === 'Box 4'), JSON.stringify(kept))
  await page.evaluate(() => document.activeElement.blur())

  // A box still on its way glides on from where it has got to.
  const jump = await page.$eval(root(12), glidesOn)
  check('a box asked elsewhere while it glides goes on from where it is seen', jump.gliding > 0 && jump.changed && jump.furthest < 1.5, JSON.stringify(jump))
  await settle()

  // What had the focus in a box that is carried by it: the control over the
  // whole of the box, and a link in one.
  const presses = (selector) => page.$eval(selector, (control) => Number(control.dataset.presses ?? 0))
  for (const [what, id, selector] of [['a box', '4', `${root(12)} [aria-label="Box 4"]`], ['a link in one', '1', `${root(12)} a`]]) {
    const kept = []
    let made = 0
    await page.$eval(selector, (control) => control.addEventListener('click', () => (control.dataset.presses = Number(control.dataset.presses ?? 0) + 1)))
    for (const how of ['let go', 'put back', ...(byTouch ? ['taken by the system'] : [])]) {
      const at = await bring(12, id)
      await page.$eval(selector, (control) => control.focus({ preventScroll: true }))
      const { drawn: before } = await look(12)
      const by = await page.$eval(selector, (control) => {
        const { x, y, width, height } = control.getBoundingClientRect()
        return { x: x + width / 2, y: y + height / 2 }
      })
      await lift(by.x, by.y)
      await settle()
      const held = await page.$eval(selector, (control) => [control.closest('[inert]') !== null, document.activeElement === control])
      const clear = await page.$eval(part(12, 'view'), edges, TOP, EDGE)
      const [other] = holdable((await look(12)).boxes, clear).filter((each) => each.id !== id).toReversed()
      await hand.to(by.x + other.x - at.x, Math.max(clear.from + 1, Math.min(clear.to - 1, by.y + other.y - at.y)), 12)
      await wait(80)
      if (how === 'let go') await hand.up()
      else if (how === 'put back') await page.keyboard.press('Escape')
      else await hand.cancel()
      await settle()
      const now = { how, held, moved: (await look(12)).drawn !== before, focus: await page.$eval(selector, (control) => document.activeElement === control) }
      if (how === 'put back') await hand.up()
      await wait(120)
      now.presses = [await presses(selector)]
      await press(selector)
      now.presses.push(await presses(selector))
      if (!held[0] || held[1] || now.moved !== (how === 'let go') || !now.focus || now.presses.join() !== `${made},${made + 1}`) kept.push(now)
      made += 1
    }
    check(`what has the focus in a box that is carried, ${what}, has it again once that is let go or put back, however, which is no press of it, and a press on it then is one`, kept.length === 0, JSON.stringify(kept))
  }
  // Box 4 is the one that single presses move, below.
  if ((await look(12)).picked !== '4') await press(`${root(12)} [aria-label="Box 4"]`)
  await page.evaluate(() => document.activeElement.blur())

  // Under reduced motion.
  const features = (...more) => page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: mode.scheme }, ...more])
  await features({ name: 'prefers-reduced-motion', value: 'reduce' })
  await away()
  const moving = [await page.$eval(root(12), running)]
  await hand.to(middle.x, middle.y, 6)
  moving.push(await page.$eval(root(12), running))
  await hand.up()
  moving.push(await page.$eval(root(12), running))
  await page.$eval(part(12, 'later'), (button) => button.click())
  moving.push(await page.$eval(root(12), running))
  await features()
  check('with less motion asked for, nothing glides', moving.every((count) => count === 0), moving.join())

  // The work of one frame at forty, with nothing else on the page, as the App
  // would have it: the kit's page holds every part there is.
  const alone = (isAlone) => page.$eval(root(40), (element, isAlone) => {
    for (const other of [...document.querySelectorAll('[id^=kit-page-]'), ...element.parentElement.children]) if (!other.contains(element)) other.hidden = isAlone
  }, isAlone)
  await alone(true)
  const bare = await show(40, 200)
  await settle()
  const boxes = holdable((await look(40)).boxes, bare)
  const [start] = boxes
  const cdp = await page.createCDPSession()
  await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 })
  await lift(start.x + GRIP[0], start.y + GRIP[1])
  await wait(400)
  await page.evaluate(timeFrames, `${root(40)} [data-slot=wall]`)
  for (let time = 0; time < 2; time += 1) for (const other of [boxes.at(-1), start, boxes.at(-2), boxes[1], boxes.at(-1), start]) await hand.to(...over(start, other, bare), 16)
  const cost = await page.evaluate(() => window.wallTimes.stop())
  await cdp.send('Emulation.setCPUThrottlingRate', { rate: 1 })
  await cdp.detach()
  await page.keyboard.press('Escape')
  await hand.up()
  await alone(false)
  await settle()
  check('at 40 the work of a frame of a drag was measured, in frames that only moved it and in frames that gave it another place', cost.moved.frames > 20 && cost.placed.frames > 2, JSON.stringify(cost))
  console.log(`  ${mode.name}: at 40, ${timesSaid(cost)}`)
}

// What timeFrames() found, in words, for the drive of whatever stands on a
// wall.
export function timesSaid({ moved, placed }) {
  const said = ({ frames, half, most }) => `${frames} frames, half of them under ${half} ms and the longest ${most}`
  return `the processor slowed four times, a frame's work while a thing moves: ${said(moved)}; and as it takes another place: ${said(placed)}`
}

// These run in the page. The upper and the lower edge of a view, and those
// between which a finger moves nothing.
function edges(view, top, edge) {
  const box = view.getBoundingClientRect()
  return { left: box.left, top: box.top, bottom: box.bottom, from: box.top + top + edge, to: box.bottom - edge }
}

// A wall as it stands: its boxes, in the order they are written; the one in
// the hand; and what the page says of it.
function wallNow(root) {
  const wall = root.querySelector('[data-slot=wall]')
  const corner = wall.getBoundingClientRect()
  const view = root.querySelector('[data-testid=view]')
  const at = (element) => {
    if (!element) return null
    const { x, y, width, height } = element.getBoundingClientRect()
    return { x, y, width, height, left: x - corner.x, above: y - corner.y }
  }
  const said = (name) => root.querySelector(`[data-testid=${name}]`).textContent
  const place = wall.querySelector('[data-slot=wall-place]')
  const carried = place?.parentElement.querySelector('[data-slot=wall-part]')
  return {
    boxes: [...wall.children].map((item) => ({ id: item.querySelector('button').textContent, ...at(item), rows: Number(/span (\d+)/.exec(item.style.gridArea)[1]) })),
    width: corner.width,
    height: corner.height,
    columns: getComputedStyle(wall).gridTemplateColumns.split(' ').length,
    place: at(place),
    part: at(carried),
    look: place && { dashes: getComputedStyle(place).borderTopStyle, shadow: window.kit.shadowed(getComputedStyle(carried).boxShadow), over: Number(getComputedStyle(place.parentElement).zIndex) },
    top: view.scrollTop,
    // How far the view scrolls by the wall and what stands under it alone,
    // whatever is carried on it.
    end: wall.offsetHeight + view.querySelector('[data-testid=under]').offsetHeight + parseFloat(getComputedStyle(view).paddingTop) + parseFloat(getComputedStyle(view).paddingBottom) - view.clientHeight,
    held: said('held'),
    said: said('said'),
    drawn: said('drawn'),
    picked: wall.querySelector('[aria-pressed=true]')?.textContent ?? null,
  }
}

// Reads, in each frame, where a view is scrolled to and how high its wall is,
// as every one of either that was seen; and whether the browser may move the
// view to hold still what it shows: before, while a box is held, and after.
function watchPage(view) {
  const wall = view.querySelector('[data-slot=wall]')
  const mayMove = () => getComputedStyle(view).overflowAnchor
  const [tops, heights, held] = [new Set(), new Set(), new Set()]
  const before = mayMove()
  let id = 0
  const read = () => {
    tops.add(Math.round(view.scrollTop))
    heights.add(wall.offsetHeight)
    if (wall.querySelector('[data-slot=wall-place]')) held.add(mayMove())
    id = requestAnimationFrame(read)
  }
  read()
  window.wallPage = { stop: () => {
    cancelAnimationFrame(id)
    return { tops: [...tops], heights: [...heights], anchors: { before, held: [...held].join(), after: mayMove() } }
  } }
}

const running = (root) => root.getAnimations({ subtree: true }).filter((animation) => animation.playState === 'running').length

// Reads, in each frame and once the wall has drawn it, how far the point the
// finger holds the box by is drawn from the finger, but where that would take
// the box more than 8 points off the wall, which holds it back.
function watchFrames(root) {
  const wall = root.querySelector('[data-slot=wall]')
  const part = root.querySelector('[data-slot=wall-place]').parentElement.querySelector('[data-slot=wall-part]')
  const [x, y] = part.style.transformOrigin.split(' ').map(parseFloat)
  let finger = null
  let id = 0
  const found = { frames: 0, furthest: 0 }
  const hear = (event) => (finger = [event.clientX, event.clientY])
  window.addEventListener('pointermove', hear, true)
  const read = () => {
    if (finger) {
      const box = part.getBoundingClientRect()
      const scale = box.width / part.offsetWidth
      const [left, top] = [finger[0] - x * scale, finger[1] - y * scale]
      const edge = wall.getBoundingClientRect()
      if (left > edge.left - 7 && top > edge.top - 7 && left + box.width < edge.right + 7 && top + box.height < edge.bottom + 7) {
        found.frames += 1
        found.furthest = Math.max(found.furthest, Math.hypot(box.left - left, box.top - top))
      }
    }
    id = requestAnimationFrame(read)
  }
  id = requestAnimationFrame(read)
  window.wallFrames = {
    stop() {
      cancelAnimationFrame(id)
      window.removeEventListener('pointermove', hear, true)
      return found
    },
  }
}

// Reads, in each frame in which the box in the hand glides home once it is
// let go, whether it lies over another, and whether that one is drawn over
// it there, into window.wallDrop.
function watchDrop(root) {
  const item = root.querySelector('[data-slot=wall-place]').parentElement
  const part = item.querySelector('[data-slot=wall-part]')
  const others = [...item.parentElement.children].filter((other) => other !== item)
  const found = (window.wallDrop = { over: 0, under: 0 })
  const read = () => {
    const isHeld = Boolean(item.querySelector('[data-slot=wall-place]'))
    if (!isHeld && !part.getAnimations().length) return
    const box = part.getBoundingClientRect()
    if (!isHeld) for (const other of others) {
      const each = other.getBoundingClientRect()
      const [left, right] = [Math.max(box.left, each.left), Math.min(box.right, each.right)]
      const [top, bottom] = [Math.max(box.top, each.top), Math.min(box.bottom, each.bottom)]
      if (right - left < 2 || bottom - top < 2) continue
      found.over += 1
      if (!part.contains(document.elementFromPoint((left + right) / 2, (top + bottom) / 2))) found.under += 1
    }
    requestAnimationFrame(read)
  }
  requestAnimationFrame(read)
}

// Two steps, the second while the first still glides: how far any box that is
// in the window before it or after is drawn, as the second begins, from where
// it was seen.
async function glidesOn(root) {
  const later = root.querySelector('[data-testid=later]')
  const items = [...root.querySelectorAll('[data-slot=wall-item]')]
  const seen = () => items.map((item) => item.getBoundingClientRect())
  const drawn = () => root.querySelector('[data-testid=drawn]').textContent
  later.click()
  for (let frame = 0; frame < 3; frame += 1) await new Promise((resolve) => requestAnimationFrame(resolve))
  const gliding = items.filter((item) => item.getAnimations().length).length
  const [before, order] = [seen(), drawn()]
  later.click()
  for (let turn = 0; turn < 20; turn += 1) await Promise.resolve()
  const after = seen()
  const inWindow = ({ top, bottom }) => bottom > 0 && top < window.innerHeight
  const far = before.map((box, at) => (inWindow(box) || inWindow(after[at]) ? Math.hypot(box.x - after[at].x, box.y - after[at].y) : 0))
  return { gliding, changed: drawn() !== order, furthest: Math.max(...far) }
}

// Times each frame, from its first callback to the first task after it is
// drawn: the drag's own work, the wall's, what stands on it, and the browser's
// layout and paint. `wall` finds the wall, whose things are written anew where
// the one that is carried takes another place.
export function timeFrames(wall) {
  const times = { moved: [], placed: [] }
  const drawn = () => [...document.querySelector(wall).children]
  let order = drawn()
  const channel = new MessageChannel()
  const frame = window.requestAnimationFrame
  let [stamp, begun] = [0, 0]
  window.requestAnimationFrame = (callback) => frame((now) => {
    if (now !== stamp) [stamp, begun] = [now, performance.now()]
    callback(now)
  })
  channel.port1.onmessage = ({ data }) => {
    const took = performance.now() - data
    const now = drawn()
    times[now.every((thing, at) => thing === order[at]) ? 'moved' : 'placed'].push(took)
    order = now
  }
  let id = 0
  const read = () => {
    channel.port2.postMessage(begun)
    id = requestAnimationFrame(read)
  }
  id = requestAnimationFrame(read)
  const sum = (all) => {
    const sorted = [...all].sort((one, other) => one - other)
    const round = (value) => Math.round(value * 10) / 10
    return { frames: all.length, half: round(sorted[Math.floor(all.length / 2)] ?? 0), most: round(sorted.at(-1) ?? 0) }
  }
  window.wallTimes = {
    stop() {
      cancelAnimationFrame(id)
      window.requestAnimationFrame = frame
      return { moved: sum(times.moved), placed: sum(times.placed) }
    },
  }
}
