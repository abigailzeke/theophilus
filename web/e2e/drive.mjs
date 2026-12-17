// What every drive shares: the handles it finds the App's parts by, how it
// listens to a page, and the measures it takes inside one.
//
// The handles, which a restyle of the App leaves alone:
// - A part is named by data-slot, in kebab case, for what it is and never
//   for how it looks. A component's root carries its own name, and a part
//   inside it a name of its own.
// - An element that is one of a kind and already has an id keeps it, and is
//   found by it.
// - A state is read from what the element already says of itself, such as
//   aria-*, disabled, open or hidden, and from data-state where nothing else
//   says it. Never from a class.
// - A handle never replaces a kit part's own data-slot: shadcn-vue's parts
//   carry one, and the kit's styles select by it. Where a handle would sit
//   on an element that is a kit part, or that a board shows becoming one,
//   it is an id if the element is one of a kind, and otherwise it sits on an
//   element of the App's own around it, with the part reached through it.
//   So a control, which a kit control replaces whole, has no data-slot: a
//   button, a field, a select, a switch, a radio or a checkbox is found by
//   its id, or through the part around it by its tag or role. A part that
//   repeats, such as a list's item or a state's word, keeps its data-slot
//   on the App's own element, which holds the kit's part when one is drawn.

// The line the page writes for each policy violation, which every drive
// hears whatever else it expects.
const VIOLATION = 'Content Security Policy refused'

// Listens to a page before it opens anything. Each policy violation, each
// message in the console and each page error is pushed to `heard`, after
// `label`. `expected` is asked of each console message but a violation's,
// and a message it answers true for is not heard: a failed load the drive
// causes on purpose, say. Also puts the measures below in the page, as
// window.e2e.
export async function listen(page, heard, { label = '', expected = () => false } = {}) {
  const hear = (line) => heard.push(label ? `${label}, ${line}` : line)
  await page.evaluateOnNewDocument(inPage, VIOLATION)
  page.on('console', (message) => {
    if (message.text().startsWith(VIOLATION) || !expected(message)) hear(`console ${message.type()}: ${message.text()}`)
  })
  page.on('pageerror', (error) => hear(`page error: ${error.message}`))
}

// A failed load, which the browser writes for every answer of 400 or more
// and every request that never reached the server.
export const failedLoad = (message) => message.text().startsWith('Failed to load resource')

// The refusals a drive provokes on purpose, each declared before it by what
// fails, a status or the network's error, and its path. The browser logs a
// failed load for each, and `forgiven` forgives that line once; `left`
// holds those declared and not yet logged.
export function refusals(origin) {
  const left = []
  return {
    left,
    declare: (what, path) => left.push({ what, path }),
    forgiven: (message) => {
      const failed = /^Failed to load resource: (?:the server responded with a status of (\d+)|(net::\w+))/.exec(message.text())
      if (!failed) return false
      const where = new URL(message.location()?.url ?? '', origin).pathname
      const what = failed[1] ? Number(failed[1]) : failed[2]
      const index = left.findIndex((each) => each.what === what && each.path === where)
      if (index < 0) return false
      left.splice(index, 1)
      return true
    },
  }
}

// Runs in the page before its own scripts.
function inPage(violation) {
  document.addEventListener(
    'securitypolicyviolation',
    (event) => console.error(`${violation} ${event.blockedURI || 'inline'} under ${event.violatedDirective}`),
    true,
  )

  // The smallest a control may be drawn, either way, in points.
  const TARGET = 44
  const CONTROLS = 'button, input, textarea, summary, select'
  const CHOICES = 'input[type=checkbox], input[type=radio], [role=checkbox], [role=radio]'

  // Whether an element is drawn nowhere: hidden, not displayed, or cut away
  // whole by a clip, as text kept only for a screen reader is.
  function unseen(element) {
    for (let at = element; at; at = at.parentElement) {
      const style = getComputedStyle(at)
      if (style.visibility === 'hidden' || style.display === 'none') return true
      if (style.clipPath === 'inset(50%)' || style.clip === 'rect(0px, 0px, 0px, 0px)') return true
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

  Object.defineProperty(window, 'e2e', { value: Object.freeze({ unseen, target, controls }) })
}
