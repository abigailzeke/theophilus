// The kit's wall, kit/pages/wall.vue, driven by e2e/kit.mjs in each of its
// modes: three, twelve and forty boxes, each wall in a view that scrolls
// beneath a top of 60 points. At every width of a phone and of a laptop the
// boxes stand with no hole between them and none over another, written in the
// order they are read in, and nothing passes the side.
//
// A box is carried on the phones by real touch events and on the laptops by
// the mouse. A finger that moves at once scrolls, and one that rests lifts;
// the page is still under a box that is carried, wherever it was scrolled
// to, and moves near the foot and just below the top, never past its own
// end; in every frame the box is under the finger; each of a dozen drops
// lands where the dashes were; one let go stays over the others until it is
// home; one brought back to its own place leaves the order as it was; Escape,
// and a gesture the system takes, put it back; what lifted a box presses
// nothing; and under reduced motion nothing glides. By single presses a box
// goes later, earlier and first, and keeps the focus where it has it. A box
// as high as what it holds follows it, and stretches none beside it.
//
// Last, the work of one frame of a drag at forty is measured with the
// processor slowed four times, and said.

const COUNTS = [3, 12, 40]
const WIDTHS = { phone: [320, 360, 390, 430], laptop: [700, 1000, 1280] }
// The view's top, the edge a finger moves the page by, and the gap.
const TOP = 60
const EDGE = 72
const GAP = 12
// How far beside its own place a box is let go: over its neighbours, and
// nearer to that place than to any other.
const ASIDE = 28
// How long a finger rests to lift, while the wall is read and arranged.
const LONG = 500
const SHORT = 250
const wait = (time) => new Promise((resolve) => setTimeout(resolve, time))
const least = (one, other) => Math.abs(one - other) < 1.5

export default async function wall(kit) {
  const { page, mode, check, state, press, settle, shoot, section } = kit
  const byTouch = mode.viewport.hasTouch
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
  const hand = byTouch ? await finger(page) : mouse(page)
  // Down on a box and lifted: by a rest, or by the mouse's first points.
  const lift = async (x, y) => {
    await hand.down(x, y)
    if (byTouch) await wait(SHORT + 80)
    else await hand.to(x + 6, y, 3)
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
      problems.push(...standing(boxes, room, columns).map((problem) => `${count}: ${problem}`))
      if (boxes.length !== count) problems.push(`${count}: ${boxes.length} boxes`)
      if (boxes.map(({ id }) => id).join() !== drawn) problems.push(`${count}: written ${boxes.map(({ id }) => id)}, and said to be drawn ${drawn}`)
    }
    problems.push(...await page.$eval(section, (element) => [...window.e2e.pastTheSide(element.querySelectorAll('*')), ...window.e2e.controls(element).problems, ...(document.documentElement.scrollWidth > window.innerWidth ? [`the page is ${document.documentElement.scrollWidth} wide`] : [])]))
    check(`at ${width}, 3, 12 and 40 boxes stand with no hole, none over another, written as they are read, and nothing passes the side`, problems.length === 0, problems.join(' | '))
  }
  await page.setViewport(mode.viewport)
  await settle()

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
  await shoot(`${root(12)} > div`, 'kit-wall-12-lifted')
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
  await shoot(`${root(12)} > div`, 'kit-wall-12-moving')
  check('carried, it is under the finger in every frame, whatever place it takes', frames > 20 && furthest < 1.5 && moved.drawn !== first.drawn, JSON.stringify({ frames, furthest, drawn: moved.drawn }))
  check('on a page that is still, and it says each order it would make', /^carried /.test(moved.said) && moved.top === scrolled, JSON.stringify({ said: moved.said, top: [scrolled, moved.top] }))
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
  await hand.to(beside.x + 40 + ASIDE, beside.y + 40 + ASIDE, 8)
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
      if (!marked.place || !samePlace(landed, marked.place) || then.drawn !== marked.drawn || !least(then.top, Math.min(now.top, Math.max(0, then.end)))) missed.push(`${one.id}: ${JSON.stringify({ landed, marked: marked.place, top: [now.top, then.top] })}`)
      missed.push(...standing(then.boxes, then.width, then.columns))
    }
    check(`at ${count}, each of six drops lands where the dashes were, on a page that is still, and leaves no hole`, missed.length === 0 && changed >= 4, `${changed} changed; ${missed.join(' | ')}`)
  }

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
  await wait(3200)
  const foot = await look(40)
  await shoot(`${root(40)} > div`, 'kit-wall-40-at-the-foot')
  check('the page is still until the finger is near an edge, which begins just below the top, and at the foot moves to its end and never past it', near === START && up < START && foot.top > START && foot.top <= foot.end + 0.5 && foot.top > foot.end - 1.5, JSON.stringify({ near, up, foot: foot.top, end: foot.end }))
  check('carried to the end of the wall, it takes a place with nothing under it', foot.place.above + foot.place.height > foot.height - 60 - GAP - 1, JSON.stringify([foot.place, foot.height, foot.drawn]))
  await hand.to(inside.x + 40, frame.top + TOP + 4, 16)
  await wait(3200)
  const head = await look(40)
  check('and below the top the page moves back to its start', head.top === 0, head.top)
  await page.keyboard.press('Escape')
  await hand.up()
  await settle()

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

  // As high as what it holds, with fewer lines and with more.
  const highs = []
  for (let time = 0; time < 2; time += 1) {
    await press(part(12, 'lines'))
    const { boxes, columns, width } = await look(12)
    const one = boxes.find(({ id }) => id === '1')
    highs.push({ over: Math.round(one.height - one.holds), rows: one.rows, problems: standing(boxes, width, columns) })
  }
  check('a box as high as what it holds follows it, and is stretched by less than a row', highs.every(({ over, problems }) => over >= 0 && over < 60 + GAP && problems.length === 0) && (byTouch || highs[0].rows < highs[1].rows), JSON.stringify(highs))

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
  await page.evaluate(timeFrames)
  for (let time = 0; time < 2; time += 1) for (const other of [boxes.at(-1), start, boxes.at(-2), boxes[1], boxes.at(-1), start]) await hand.to(...over(start, other, bare), 16)
  const cost = await page.evaluate(() => window.wallTimes.stop())
  await cdp.send('Emulation.setCPUThrottlingRate', { rate: 1 })
  await cdp.detach()
  await page.keyboard.press('Escape')
  await hand.up()
  await alone(false)
  await settle()
  check('at 40 the work of a frame of a drag was measured, in frames that only moved it and in frames that gave it another place', cost.moved.frames > 20 && cost.placed.frames > 2, JSON.stringify(cost))
  const said = ({ frames, half, most }) => `${frames} frames, half of them under ${half} ms and the longest ${most}`
  console.log(`  ${mode.name}: at 40, the processor slowed four times, a frame's work while a box moves: ${said(cost.moved)}; and as it takes another place: ${said(cost.placed)}`)
}

// A finger, by the browser's own touch events.
async function finger(page) {
  const cdp = await page.createCDPSession()
  let at = [0, 0]
  const send = (type, points) => cdp.send('Input.dispatchTouchEvent', { type, touchPoints: points.map(([x, y]) => ({ x, y, radiusX: 8, radiusY: 8, force: 1, id: 1 })) })
  return {
    down: (...to) => send('touchStart', [(at = to)]),
    async to(x, y, steps) {
      const from = at
      for (let step = 1; step <= steps; step += 1) {
        at = [from[0] + ((x - from[0]) * step) / steps, from[1] + ((y - from[1]) * step) / steps]
        await send('touchMove', [at])
        await wait(16)
      }
    },
    up: () => send('touchEnd', []),
    cancel: () => send('touchCancel', []),
  }
}

function mouse(page) {
  let at = [0, 0]
  return {
    async down(...to) {
      at = to
      await page.mouse.move(...to)
      await page.mouse.down()
    },
    async to(x, y, steps) {
      const from = at
      for (let step = 1; step <= steps; step += 1) {
        at = [from[0] + ((x - from[0]) * step) / steps, from[1] + ((y - from[1]) * step) / steps]
        await page.mouse.move(...at)
        await wait(16)
      }
    },
    async up() {
      await page.mouse.up()
      await page.mouse.move(0, 0)
    },
  }
}

const samePlace = (one, other) => ['x', 'y', 'width', 'height'].every((side) => least(one[side], other[side]))

// What is wrong with how boxes stand: down each column, from the wall's own
// top, each begins a gap below the last; and they are written in the order
// they are read in.
function standing(boxes, room, columns) {
  const problems = []
  const column = (room + GAP) / columns
  for (let at = 0; at < columns; at += 1) {
    const x = at * column + (column - GAP) / 2
    let foot = -GAP
    for (const each of boxes.filter((one) => one.left < x && one.left + one.width > x).sort((one, other) => one.above - other.above)) {
      if (!least(each.above, foot + GAP)) problems.push(`${each.id} begins at ${each.above} in column ${at + 1}, below ${foot}`)
      foot = each.above + each.height
    }
  }
  const read = [...boxes].sort((one, other) => (least(one.above, other.above) ? one.left - other.left : one.above - other.above))
  if (read.some(({ id }, at) => id !== boxes[at].id)) problems.push(`read ${read.map(({ id }) => id)}, and written ${boxes.map(({ id }) => id)}`)
  return problems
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
    boxes: [...wall.children].map((item) => {
      const button = item.querySelector('button')
      const lines = button.parentElement.lastElementChild
      return { id: button.textContent, ...at(item), rows: Number(/span (\d+)/.exec(item.style.gridArea)[1]), holds: lines.getBoundingClientRect().bottom - item.getBoundingClientRect().top + 8 }
    }),
    width: corner.width,
    height: corner.height,
    columns: getComputedStyle(wall).gridTemplateColumns.split(' ').length,
    place: at(place),
    part: at(carried),
    look: place && { dashes: getComputedStyle(place).borderTopStyle, shadow: window.kit.shadowed(getComputedStyle(carried).boxShadow), over: Number(getComputedStyle(place.parentElement).zIndex) },
    top: view.scrollTop,
    // How far the view scrolls by the wall alone, whatever is carried on it.
    end: wall.offsetHeight + parseFloat(getComputedStyle(view).paddingTop) + parseFloat(getComputedStyle(view).paddingBottom) - view.clientHeight,
    held: said('held'),
    said: said('said'),
    drawn: said('drawn'),
    picked: wall.querySelector('[aria-pressed=true]')?.textContent ?? null,
  }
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

// Two steps, the second while the first still glides: how far any box is
// drawn, as the second begins, from where it was seen.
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
  return { gliding, changed: drawn() !== order, furthest: Math.max(...before.map((box, at) => Math.hypot(box.x - after[at].x, box.y - after[at].y))) }
}

// Times each frame, from its first callback to the first task after it is
// drawn: the drag's own work, the wall's, and the browser's layout and paint.
function timeFrames() {
  const times = { moved: [], placed: [] }
  const drawn = () => document.querySelector('[data-testid=kit-wall-40] [data-testid=drawn]').textContent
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
    times[now === order ? 'moved' : 'placed'].push(took)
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
