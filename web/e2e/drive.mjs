// What every drive shares: the handles it finds the App's parts by, what it
// hears from each page, and the measures it takes inside one.
//
// The handles, which a restyle of the App leaves alone:
// - A part of the App's is named by data-testid, in kebab case, for what it
//   is and never for how it looks. A component's root carries its own name,
//   and a part inside it a name of its own. Given where a component is used,
//   a data-testid replaces the one on its root, as Vue lets an attribute
//   given to a component do: the user's name is the instance's.
// - data-slot is the kit's, and the App writes none: shadcn-vue's parts
//   carry their own, and the kit's styles select by it. A data-testid may
//   sit on any element, a kit part among them, beside the part's own
//   data-slot. No style, in a stylesheet or a class, selects by data-testid.
// - An element that is one of a kind and had an id before it had a handle
//   keeps the id, and is found by it.
// - A variant is read from the part's own data-variant or data-size, as the
//   kit's parts carry them. A state is read from what the element already
//   says of itself, such as aria-*, disabled, open or hidden, and from
//   data-state where nothing else says it. Never from a class.
// - What is kept from the eye is measured where it is drawn, by `unseen`.

// The line the page writes for each policy violation, which a drive always
// hears, whatever refusals it has declared.
const VIOLATION = 'Content Security Policy refused'

// The drive's one heard list: each policy violation, each message in the
// console and each page error of every page it listens to, after the
// page's label.
export const heard = []

// The refusals the drive has said it provokes and the browser has not yet
// logged, each as { what, path }.
const awaited = []

// The spans the drive has opened, in each of which every refusal of a kind
// under a path, by one page, is expected: each as { page, what, under,
// mayBeNone, logged, open }.
const spans = []

// What the browser logs for a refusal: what was refused, and where.
const REFUSALS = [
  // A load the server refused, by its status, or that never reached it, by
  // the network's error.
  {
    pattern: /^Failed to load resource: (?:the server responded with a status of (\d+)|(net::\w+))/,
    what: (found) => (found[1] ? Number(found[1]) : found[2]),
    url: (found, message) => message.location()?.url,
  },
  // A response refused as a script for its type.
  { pattern: /^Refused to execute script from '([^']+)'/, what: () => 'script', url: (found) => found[1] },
  // A page that refuses to be framed.
  { pattern: /^Framing '([^']+)' violates/, what: () => 'frame', url: (found) => found[1] },
]

// Listens to a page before it opens anything: what it logs and throws goes
// to `heard`, but for the refusals the drive has declared.
export async function listen(page, { label = '' } = {}) {
  const hear = (line) => heard.push(label ? `${label}, ${line}` : line)
  await page.evaluateOnNewDocument(reportViolations, VIOLATION)
  page.on('console', (message) => {
    const at = message.location()?.url
    if (!takeRefusal(page, message)) hear(`console ${message.type()}: ${message.text()}${at ? ` (at ${new URL(at).pathname})` : ''}`)
  })
  page.on('pageerror', (error) => hear(`page error: ${error.message}`))
}

// Declares a refusal the drive is about to provoke, by what is refused, a
// status, the network's error, 'script' or 'frame', and the path refused.
// The browser logs it once, and that line is not heard.
export function refuse(what, path) {
  awaited.push({ what, path })
}

// Declares that, from now until close(), every load `page` has refused
// with `what` under the path `under` is expected, however many, when which
// of its loads are refused is a matter of timing. A refusal of another
// kind, of another path, by another page, or logged before the span
// opened or after it closed is heard; so is a span never closed, and one
// in which nothing was refused, unless it is opened with `mayBeNone`, where
// whether any is refused at all is a matter of timing too.
export function openRefusals(page, what, under, { mayBeNone = false } = {}) {
  const span = { page, what, under, mayBeNone, logged: 0, open: true }
  spans.push(span)
  return {
    close: () => {
      span.open = false
    },
  }
}

// What a press on a control would be taken by: neither disabled, as the
// permission request's answers are while it is inert or an answer is on its
// way, nor held by aria-disabled, as Allow and Always allow are while the
// end of a tall thing waits to be seen. A selector, to be joined to one.
export const FREE = ':not([disabled], [aria-disabled=true])'

// Past the first moments in which what has only just come takes no press, as a
// dialog of the kit's, the dashboard, the view that a way back leads to, Send as
// it takes Stop's place, and the dashboard's Edit and Done as each becomes the
// other, in milliseconds.
export const TAKES = 500
const pastFirstMoments = () => new Promise((resolve) => setTimeout(resolve, TAKES))

// Presses Send in the message box, as `press` presses what a selector finds, once
// it takes a press: once it is there and can be pressed, and past the first
// moments after it has taken Stop's place, as straight after a reply.
export async function pressSend(page, press = (send) => page.click(send)) {
  const send = `[data-testid=composer-send][data-state=send]${FREE}`
  await page.waitForSelector(send)
  await pastFirstMoments()
  await press(send)
}

// Presses the way back of the view that is shown, the one in the frame's top, as
// `press` presses what a selector finds, or by whatever else `press` does, as
// Escape, and waits until the view that it leads to takes a press.
export async function goBack(page, press = (back) => page.click(back)) {
  await press('#back-to-conversation')
  await pastFirstMoments()
}

// Two taps on what `selector` finds, or the second on what `second` does, `gap` ms
// apart, as the two of a double tap are; and what the second one fell on, by its
// ID, its handle or its element. Null where the machine was late with it, so that
// it began past the first moments of what the first one brought.
export async function tapTwice(page, selector, { gap = 60, second = selector } = {}) {
  const middleOf = (where) =>
    page.$eval(where, (each) => {
      const box = each.getBoundingClientRect()
      return [box.left + box.width / 2, box.top + box.height / 2]
    })
  await page.evaluate(() => {
    window.__taps = []
    if (window.__hearsTaps) return
    window.__hearsTaps = true
    for (const type of ['pointerdown', 'click']) {
      window.addEventListener(type, ({ target, timeStamp }) => {
        const on = target.closest('button, a, textarea') ?? target
        window.__taps.push({ type, at: timeStamp, on: on.id || on.dataset.testid || on.localName })
      }, true)
    }
  })
  const [first, then] = [await middleOf(selector), await middleOf(second)]
  await page.touchscreen.tap(...first)
  await new Promise((resolve) => setTimeout(resolve, gap))
  await page.touchscreen.tap(...then)
  await pastFirstMoments()
  return page.evaluate(() => {
    const click = window.__taps.find(({ type }) => type === 'click')
    const second = window.__taps.filter(({ type }) => type === 'pointerdown').at(-1)
    return second.at - click.at < 350 ? second.on : null
  })
}

// Opens each section of Settings named by its key, agent, session, you or
// log, all of which stand closed as Settings opens, and waits until it has
// opened to its whole height. One that is open is left open.
export async function openSections(page, ...keys) {
  for (const key of keys) {
    await page.waitForSelector(`#settings-${key}`)
    await page.$eval(`#settings-${key}`, (head) => head.getAttribute('aria-expanded') === 'true' || head.click())
    await page.waitForFunction((section) => {
      const content = document.querySelector(`#settings-section-${section} [data-slot=collapsible-content]`)
      return !content.hasAttribute('hidden') && content.getAnimations().every((each) => each.playState === 'finished')
    }, {}, key)
  }
}

// What the tile of the panel of that ID says first, read where the user reads
// it: on the dashboard, which the message box's button opens and its own way
// back leaves for the conversation, with the pointer and the focus where they
// were. The button is pressed once the App has drawn what it opened with, since
// before that the browser has yet to look for what takes the focus by itself,
// and says in the console that something has it. It waits until the tile says
// `words`, or, given none, anything, and then has `look`, where given, read more
// of it there; and, back in the conversation, until that takes a press.
export async function tileSays(page, id, words = null, timeout = 10000, look = null) {
  const had = await page.evaluateHandle(() => document.activeElement)
  const said = ([where, meant]) => {
    const first = document.querySelector(where)?.innerText.trim().split('\n')[0].trim()
    return first && (meant === null || first === meant) ? first : null
  }
  const tile = `[data-testid=dashboard-view] [data-panel="${id}"] [data-testid=tile-lead]`
  await page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))
  await page.$eval('#open-dashboard', (button) => button.click())
  let found
  try {
    found = await (await page.waitForFunction(said, { timeout }, [tile, words])).jsonValue()
  } catch {
    throw new Error(`within ${timeout} ms the tile of "${id}" said not "${words}" but ${JSON.stringify(await page.evaluate(said, [tile, null]))}`)
  }
  await look?.()
  await page.$eval('[data-testid=dashboard-back]', (button) => button.click())
  await page.waitForFunction(() => document.activeElement?.id === 'open-dashboard')
  await had.evaluate((element) => (element === document.body ? document.activeElement.blur() : element.focus({ preventScroll: true })))
  await pastFirstMoments()
  return found
}

// The closing check's name, the same in every drive.
export const QUIET = 'no page wrote to the console or broke its content security policy, and every refusal declared was logged'

// The closing check: every line heard, every refusal declared that the
// browser never logged, and every span of refusals never closed or in which
// none was logged that had to be. Empty when the drive's pages kept quiet.
export function quiet() {
  return [
    ...heard,
    ...awaited.map(({ what, path }) => `a refusal declared and never logged: ${what} at ${path}`),
    ...spans.filter((span) => span.open).map(({ what, under }) => `refusals declared and never closed: ${what} under ${under}`),
    ...spans.filter((span) => !span.logged && !span.mayBeNone).map(({ what, under }) => `refusals declared and none logged: ${what} under ${under}`),
  ]
}

// Takes the refusal a console message of `page` logs, out of those awaited
// or into the count of a span open on that page, and says whether there
// was one.
function takeRefusal(page, message) {
  const refusal = refusalIn(message)
  if (!refusal) return false
  const { what, path } = refusal
  const index = awaited.findIndex((each) => each.what === what && each.path === path)
  if (index >= 0) {
    awaited.splice(index, 1)
    return true
  }
  const span = spans.find((each) => each.open && each.page === page && each.what === what && path.startsWith(each.under))
  if (!span) return false
  span.logged += 1
  return true
}

// What a console message logs as refused, as { what, path }, or null. A
// violation of the page's own policy is never a refusal.
function refusalIn(message) {
  const text = message.text()
  if (text.startsWith(VIOLATION)) return null
  for (const refusal of REFUSALS) {
    const found = refusal.pattern.exec(text)
    if (found) return { what: refusal.what(found), path: new URL(refusal.url(found, message) ?? '/', 'http://drive').pathname }
  }
  return null
}

// Runs in the page before its own scripts: a line in its console for each
// violation of its policy.
function reportViolations(violation) {
  document.addEventListener(
    'securitypolicyviolation',
    (event) => console.error(`${violation} ${event.blockedURI || 'inline'} under ${event.violatedDirective}`),
    true,
  )
}

// Puts the measures in a page before it opens anything, as window.e2e.
export async function measure(page) {
  await page.evaluateOnNewDocument(measures)
}

// Runs in the page before its own scripts.
function measures() {
  // The smallest a control may be drawn, either way, in points, and the
  // least contrast its text may have.
  const TARGET = 44
  const CONTRAST = 4.5
  // Every element a press can land on as a control.
  const CONTROLS = [
    'button, input, textarea, summary, select',
    ...['button', 'switch', 'checkbox', 'radio', 'menuitem', 'menuitemradio', 'menuitemcheckbox', 'option', 'tab'].map((role) => `[role=${role}]`),
  ].join(', ')
  const CHOICES = 'input[type=checkbox], input[type=radio], [role=checkbox], [role=radio]'
  // The parts made to slide sideways in a box of their own: a table and a
  // block of code of a Markdown text, and the files of a message being
  // written.
  const SIDEWAYS = '[data-testid=reply-table], [data-testid=document-table], pre:has(> code), [data-testid=file-tray] > ul'

  // Whether an element is drawn nowhere: not displayed, hidden, wholly
  // transparent, or cut away whole by a clip, as text kept only for a
  // screen reader is. The old clip property cuts only a box placed
  // absolutely or fixed.
  function unseen(element) {
    if (!element.checkVisibility({ visibilityProperty: true, opacityProperty: true })) return true
    for (let at = element; at; at = at.parentElement) {
      const style = getComputedStyle(at)
      if (style.clipPath === 'inset(50%)') return true
      if (style.clip === 'rect(0px, 0px, 0px, 0px)' && (style.position === 'absolute' || style.position === 'fixed')) return true
    }
    return false
  }

  // Where a press on a control lands: a checkbox or a radio takes the press
  // anywhere on its label.
  function target(control) {
    const label = control.matches(CHOICES) ? (control.closest('label') ?? control.labels?.[0]) : null
    return (label ?? control).getBoundingClientRect()
  }

  // Each control drawn inside `root` that is under 44 by 44 points, as a
  // line naming it, and the smallest of them all.
  function controls(root = document) {
    const problems = []
    let smallest = null
    for (const control of root.querySelectorAll(CONTROLS)) {
      if (unseen(control)) continue
      const box = target(control)
      if (!box.width) continue
      const what = (control.getAttribute('aria-label') || control.textContent || control.placeholder || control.value || control.tagName).trim().slice(0, 30)
      const size = `${Math.round(box.width)} by ${Math.round(box.height)}`
      if (!smallest || box.width * box.height < smallest.area) smallest = { area: box.width * box.height, size, what }
      if (box.width < TARGET - 0.5 || box.height < TARGET - 0.5) problems.push(`a control of ${size}: "${what}"`)
    }
    return { problems, smallest }
  }

  // A colour as { r, g, b, a }, in whatever words the page computes it, a mixed
  // one's among them, or null for what is none: read by one pixel, and kept by
  // those words. It is painted whole for its red, green and blue, and as it is
  // for its share, since a pixel keeps the less of a colour the less there is.
  const pixel = new OffscreenCanvas(1, 1).getContext('2d', { willReadFrequently: true })
  const known = new Map()
  function paint(colour) {
    pixel.clearRect(0, 0, 1, 1)
    pixel.fillStyle = colour
    pixel.fillRect(0, 0, 1, 1)
    return pixel.getImageData(0, 0, 1, 1).data
  }
  function parse(colour) {
    if (!known.has(colour)) {
      const isColour = CSS.supports('color', colour)
      const [r, g, b] = isColour ? paint(`rgb(from ${colour} r g b / 1)`) : []
      known.set(colour, isColour ? { r, g, b, a: paint(colour)[3] / 255 } : null)
    }
    return known.get(colour)
  }
  function luminance({ r, g, b }) {
    const linear = (v) => {
      v /= 255
      return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4)
    }
    return 0.2126 * linear(r) + 0.7152 * linear(g) + 0.0722 * linear(b)
  }
  const blend = (top, under) => ({ r: top.r * top.a + under.r * (1 - top.a), g: top.g * top.a + under.g * (1 - top.a), b: top.b * top.a + under.b * (1 - top.a), a: 1 })
  function ratio(a, b) {
    const [high, low] = [luminance(a), luminance(b)].sort((x, y) => y - x)
    return (high + 0.05) / (low + 0.05)
  }
  // The colour behind an element: its own and its ancestors' grounds, laid
  // over the page's.
  function behind(element) {
    const layers = []
    for (let at = element; at; at = at.parentElement) {
      const ground = parse(getComputedStyle(at).backgroundColor)
      if (ground && ground.a > 0) layers.push(ground)
      if (ground && ground.a === 1) break
    }
    let colour = parse(getComputedStyle(document.body).backgroundColor) ?? { r: 255, g: 255, b: 255, a: 1 }
    for (let index = layers.length - 1; index >= 0; index -= 1) colour = blend(layers[index], colour)
    return colour
  }
  function opacity(element) {
    let found = 1
    for (let at = element; at; at = at.parentElement) found *= Number(getComputedStyle(at).opacity)
    return found
  }
  const named = (element) => element.getAttribute('data-testid') || element.tagName.toLowerCase()

  // An element's words, one space between them, as the eye has them, less
  // what is drawn nowhere, and as a screen reader has them, less what is
  // hidden from it.
  function said(element) {
    if (!element) return { eye: null, heard: null }
    const texts = []
    const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT)
    for (let node = walker.nextNode(); node; node = walker.nextNode()) texts.push(node)
    const words = (kept) => texts.filter(kept).map((node) => node.textContent).join('').replace(/\s+/g, ' ').trim()
    return { eye: words((node) => !unseen(node.parentElement)), heard: words((node) => !node.parentElement.closest('[aria-hidden=true]')) }
  }

  // The elements drawn inside `root` that hold text of their own, in the
  // window, or anywhere with `anywhere`.
  function texts(root = document.body, { anywhere = false } = {}) {
    const found = new Set()
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT)
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      const element = node.parentElement
      if (!node.textContent.trim() || !element || found.has(element) || unseen(element)) continue
      const box = element.getBoundingClientRect()
      if (!box.width || !box.height) continue
      if (!anywhere && (box.bottom < 0 || box.top > window.innerHeight)) continue
      found.add(element)
    }
    return [...found]
  }

  // How far an element's own ground stands from what it is laid on.
  const stands = (element) => ratio(behind(element), behind(element.parentElement))

  // The contrast of each element's text against what is behind it: a line
  // for each under 4.5 to 1, and the lowest of all, with where it is.
  function contrast(elements) {
    const problems = []
    let lowest = 99
    let lowestWhere = ''
    for (const element of elements) {
      const under = behind(element)
      const ink = parse(getComputedStyle(element).color)
      const found = ratio(blend({ ...ink, a: ink.a * opacity(element) }, under), under)
      const words = element.textContent.trim()
      if (found < lowest) {
        lowest = found
        lowestWhere = `"${words.slice(0, 30)}" (${named(element)})`
      }
      if (found < CONTRAST) problems.push(`contrast ${found.toFixed(2)}: "${words.slice(0, 40)}" (${named(element)})`)
    }
    return { problems, lowest, lowestWhere }
  }

  // The contrast of the placeholder of each empty field drawn.
  function placeholders() {
    const problems = []
    let lowest = 99
    let lowestWhere = ''
    for (const field of document.querySelectorAll('textarea, input')) {
      if (unseen(field) || field.value || !field.placeholder) continue
      const under = behind(field)
      const found = ratio(blend(parse(getComputedStyle(field, '::placeholder').color), under), under)
      if (found < lowest) {
        lowest = found
        lowestWhere = `the placeholder "${field.placeholder}"`
      }
      if (found < CONTRAST) problems.push(`contrast ${found.toFixed(2)}: the placeholder "${field.placeholder}"`)
    }
    return { problems, lowest, lowestWhere }
  }

  // Each of `elements` drawn past the window's side, less what an ancestor
  // that does not let its content overflow cuts away; and each that scrolls
  // down and holds what is wider than itself, which its own side then cuts,
  // or which slides all of it sideways, but for the parts made to.
  function pastTheSide(elements = document.querySelectorAll('body *')) {
    const problems = []
    for (const element of elements) {
      if (unseen(element)) continue
      const box = element.getBoundingClientRect()
      if (!box.width || !box.height) continue
      const over = element.scrollWidth - element.clientWidth
      if (over > 0 && /auto|scroll/.test(getComputedStyle(element).overflowY) && !element.matches(SIDEWAYS)) problems.push(`past the side: what ${named(element)} holds, by ${over}`)
      let left = box.left
      let right = box.right
      for (let at = element.parentElement; at; at = at.parentElement) {
        if (getComputedStyle(at).overflowX !== 'visible') {
          const clip = at.getBoundingClientRect()
          left = Math.max(left, clip.left)
          right = Math.min(right, clip.right)
        }
      }
      if (right > left && (left < -0.5 || right > window.innerWidth + 0.5)) problems.push(`past the side: ${named(element)}`)
    }
    return problems
  }

  // Whether an element draws A's hairline over its edge, as the portrait
  // does: on its ::after, an inset shadow a point wide at the least, of the
  // theme's ink at a share above 0.
  function hairline(element) {
    const probe = document.createElement('i')
    probe.style.color = 'var(--stone-ink)'
    document.body.append(probe)
    const ink = parse(getComputedStyle(probe).color)
    probe.remove()
    const shadow = getComputedStyle(element, '::after').boxShadow
    if (!ink || shadow === 'none') return false
    return shadow.split(/,(?![^(]*\))/).some((one) => {
      const colour = parse(one.match(/rgba?\([^)]*\)/)?.[0] ?? '')
      const spread = parseFloat(one.replace(/rgba?\([^)]*\)/, '').match(/-?[\d.]+px/g)?.[3] ?? '0')
      return /\binset\b/.test(one) && spread >= 1 && colour !== null && colour.a > 0 && colour.r === ink.r && colour.g === ink.g && colour.b === ink.b
    })
  }

  // A token of the theme as the page computes it: `colour('primary')` is
  // --color-primary as a colour, and `themed('border-top-left-radius',
  // '--radius-md')` any other token as the property it is read through.
  function themed(property, token) {
    const probe = document.createElement('i')
    probe.style.setProperty(property, `var(${token})`)
    document.body.append(probe)
    const found = getComputedStyle(probe).getPropertyValue(property)
    probe.remove()
    return found
  }
  const colour = (name) => themed('color', `--color-${name}`)
  // A colour of the theme at one of its strengths, as the page computes it:
  // `mixed('glass', 'glass')` is --color-glass at --opacity-glass.
  function mixed(name, strength) {
    const probe = document.createElement('i')
    probe.style.setProperty('background-color', `color-mix(in oklab, var(--color-${name}) var(--opacity-${strength}), transparent)`)
    document.body.append(probe)
    const found = getComputedStyle(probe).backgroundColor
    probe.remove()
    return found
  }

  // Where what a view shows begins: the top's lower edge. Each view's
  // scroller reaches up beneath the top, so that what lies above this line
  // is under the top, and a part is in view only below it.
  const topEdge = () => document.querySelector('[data-testid=top]').getBoundingClientRect().bottom
  // Where it ends: the foot's upper edge, beneath which the conversation passes
  // on. In every other view the foot has no height, so that this is the screen's
  // own end there, as it is where there is no foot.
  const footEdge = () => document.querySelector('[data-testid=foot]')?.getBoundingClientRect().top ?? window.innerHeight

  // The screen as it stands: the page's width, the contrast of its text
  // and of its placeholders, the size of its controls, and what runs past
  // its side.
  function audit() {
    const problems = []
    if (document.documentElement.scrollWidth > window.innerWidth) problems.push(`the page is ${document.documentElement.scrollWidth} wide`)
    const text = contrast(texts())
    const held = placeholders()
    const pressed = controls()
    problems.push(...text.problems, ...held.problems, ...pressed.problems, ...pastTheSide())
    const lowest = held.lowest < text.lowest ? held : text
    return { problems, lowest: lowest.lowest, lowestWhere: lowest.lowestWhere, smallest: pressed.smallest }
  }

  Object.defineProperty(window, 'e2e', { value: Object.freeze({ unseen, controls, said, texts, stands, contrast, pastTheSide, hairline, parse, themed, colour, mixed, topEdge, footEdge, audit }) })
}
