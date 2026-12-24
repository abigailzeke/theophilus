// The capsule of a panel of the dashboard, kit/pages/panel-capsule.vue,
// driven by e2e/kit.mjs in each of its modes: closed, as wide as what it
// says, its two lines and what stands at their start, with the panel's mark
// at the corner of a monogram or of a dated picture, on the theme's fill or
// on its tool's state, with nothing blurred of its own; a pair whose name
// gives way to its value; open, as wide as it is let be, the title over the
// panel whole; its one control, its name, its ring and the presses that open
// it and close it; its words and its marks, from pixels, over black passing
// beneath it and over white, at rest and, on a laptop, under the pointer;
// and, on a phone, its control and its sides at each width.
import { atWidths, fixtures, lowestOf, pointedAt, wholeWords } from './panel-look.mjs'

export { fixtures }

const FILL = { fill: 'popover', words: 'popover-foreground', over: 'muted-foreground', mark: 'primary-text' }
const WANTING = { fill: 'warning-subtle', words: 'warning', over: 'warning', mark: 'warning' }
const WRONG = { fill: 'destructive-subtle', words: 'destructive', over: 'destructive', mark: 'destructive' }

// Each closed: its two lines, its ground, what stands at its start, and why
// it is not newer. A pair's second line is its name and its value.
const CLOSED = {
  'time': ['Today at 18:30', 'Call with Nina', FILL, 'mark'],
  'who': ['Casa Lucerna', 'Your arrival on Monday', FILL, 'monogram'],
  'picture': ['Today at 08:10', 'oltrarno-map.png', FILL, 'picture'],
  'title': ['Reading list', 'The Stones of Florence', FILL, 'mark'],
  'share': ['Weekly usage', '24%', FILL, 'ring'],
  'status': ['Memory', 'Up to date', FILL, 'mark'],
  'pair': ['Trip budget', ['Left to spend:', '£366'], FILL, 'mark'],
  'questions': ['Work queue', '3 for you', FILL, 'mark'],
  'line': ['Weather', 'Rain from 15:00, clearing by the evening.', FILL, 'mark'],
  'loading': ['Google Calendar', null, FILL, 'mark'],
  'kept': ['Casa Lucerna', 'Your arrival on Monday', FILL, 'monogram', 'Could not refresh.'],
  'again': ['Casa Lucerna', 'Your arrival on Monday', FILL, 'monogram', 'Could not refresh.'],
  'kept-well': ['Memory', 'Up to date', FILL, 'mark', 'The memory is unavailable.'],
  'never': ['Memory', 'The memory is unavailable.', WRONG, 'mark'],
  'never-pending': ['Trains', 'Still connecting', FILL, 'mark', 'Could not load this panel.'],
  'empty': ['Recent files', 'No files yet.', FILL, 'mark'],
  'nothing': ['Reading list', 'Nothing to show.', FILL, 'mark'],
  'wanting': ['Trains', 'Needs sign-in', WANTING, 'mark'],
  'wrong': ['Trains', 'Failed', WRONG, 'mark'],
  'wanting-kept': ['Trains', 'Needs sign-in', WANTING, 'mark', 'Could not refresh.'],
  'wrong-kept': ['Trains', 'Failed', WRONG, 'mark', 'Could not refresh.'],
  'connected': ['Google Drive', 'Connected', FILL, 'mark'],
  'off': ['Example Board', 'Turned off', FILL, 'mark'],
  'unlit': ['Backups', 'Disk full', WRONG, 'mark'],
  'lost': ['Today at 08:10', 'oltrarno-map.png', FILL, 'lost'],
}
// The mark at the corner of what stands at the start, where that is not the
// mark itself and the title is not there to say which tool it is.
const CORNERS = { who: 'mail', kept: 'mail', again: 'mail', picture: 'files', lost: 'files' }
const LONGS = ['long', 'long-who', 'long-status', 'long-pair']
// Each open: how many blocks it draws, and its mark's colour.
const OPEN = { time: 1, who: 1, picture: 1, title: 1, share: 1, status: 2, pair: 1, questions: 1, line: 2, loading: 0, kept: 1, 'kept-well': 1, again: 1, never: 1, 'never-pending': 1, empty: 1, nothing: 1, wanting: 2, wrong: 2, 'wanting-kept': 1, 'wrong-kept': 1, connected: 2, off: 2, unlit: 1, lost: 1 }

export default async function panelCapsule(kit) {
  const { page, mode, check, state, section, press, tabTo, settle, shoot } = kit
  await page.waitForFunction((where) => [...document.querySelectorAll(`${where} [data-testid=panel-picture] img`)].every((img) => img.complete), {}, section)

  for (const [each, [over, main, tone, start, kept = null]] of Object.entries(CLOSED)) {
    const problems = await page.$eval(state(`capsule-${each}`), closedLook, { over, main: [main].flat(), tone, start, kept, corner: CORNERS[each] ?? null })
    check(`capsule-${each}: 52 tall and as wide as what it says, on ${tone === FILL ? 'the theme\'s fill, with nothing blurred of its own' : 'its state\'s own ground'}, ${main === null ? 'its title over a shape' : 'its two lines, small and grey over semibold'}, ${start} at their start${CORNERS[each] ? ' with the panel\'s mark at its corner' : ''}`, problems.length === 0, problems.join(' | '))
  }
  const roomy = await page.$eval(state('capsule-roomy'), (root) => [root.firstElementChild.getBoundingClientRect().width, root.clientWidth])
  check('capsule-roomy: closed, it is no wider than what it says where it has more room', roomy[0] > 100 && roomy[0] < roomy[1] / 2, roomy.join(' of '))
  for (const each of LONGS) {
    const problems = await page.$eval(state(`capsule-${each}`), longLook)
    check(`capsule-${each}: words as long as the server lets any be end in an ellipsis, each in one line, and it is no wider than its room`, problems.length === 0, problems.join(' | '))
  }
  const gives = await page.$eval(state('capsule-long-name'), pairLook)
  check('capsule-long-name: a pair\'s name too long for its line ends in an ellipsis before its value, which is whole', gives.length === 0, gives.join(' | '))
  for (const [each, blocks] of Object.entries(OPEN)) {
    const problems = [...await page.$eval(state(`capsule-open-${each}`), openLook, { blocks, mark: (CLOSED[each][2]).mark, kept: CLOSED[each][4] ?? null }), ...await page.$eval(state(`capsule-open-${each}`), wholeWords)]
    check(`capsule-open-${each}: as wide as its room, on the theme's fill, its title beside the panel's mark, a chevron up at the end, and the panel whole under them`, problems.length === 0, problems.join(' | '))
  }

  // The name in Chrome's accessibility tree, closed and open, and what
  // describes one that could not be read again.
  const names = []
  for (const each of ['capsule-who', 'capsule-open-who', 'capsule-kept', 'capsule-open-kept', 'capsule-questions', 'capsule-open-questions']) {
    const heard = await page.accessibility.snapshot({ root: await page.$(`${state(each)} [data-testid=capsule-control]`) })
    names.push([heard?.role, heard?.name?.replace(/[\u2068\u2069]/g, ''), heard?.description ?? null, Boolean(heard?.expanded), heard?.children?.length ?? 0])
  }
  const name = 'Gmail: Casa Lucerna: Your arrival on Monday. 2 more.'
  check('a screen reader hears one button: closed, by the title and the glance\'s sentence; open, by the title alone, and why it is not newer after it', JSON.stringify(names) === JSON.stringify([['button', name, null, false, 0], ['button', 'Gmail', null, true, 0], ['button', `${name} Could not refresh.`, null, false, 0], ['button', 'Gmail', 'Could not refresh.', true, 0], ['button', 'Work queue: 3 for you. Which night suits dinner with Nina?', null, false, 0], ['button', 'Work queue', null, true, 0]]), JSON.stringify(names))
  const suggested = await page.$eval(`${state('capsule-open-questions')} [data-slot=item-description]`, (line) => line.textContent.trim().replace(/[\u2068\u2069]/g, ''))
  check('capsule-open-questions: what is suggested in a question is said as the agent\'s, by its name', suggested === 'Lark suggests: Tuesday at 20:00. Wednesday is the night before your early train.', suggested)

  // Six, over a stand-in for the conversation: one opens at a press in its
  // place, and closes at the next, by a finger and by the keyboard.
  const six = state('capsule-six')
  const second = `${six} li:nth-child(2) [data-testid=capsule-control]`
  const seen = () => page.$eval(second, (control) => {
    const capsule = control.closest('[data-testid=panel-capsule]')
    return { open: control.getAttribute('aria-expanded'), wide: Math.round(capsule.getBoundingClientRect().width) === Math.round(control.closest('ul').getBoundingClientRect().width), whole: Boolean(capsule.querySelector('[data-testid=capsule-whole]')), others: control.closest('ul').querySelectorAll('[data-open]').length, focused: document.activeElement === control }
  })
  const rest = await seen()
  await press(second)
  const opened = await seen()
  await shoot(six, 'kit-capsule-six-opened')
  await press(second)
  const closed = await seen()
  await tabTo(`${six} li:first-child [data-testid=capsule-control]`)
  await page.keyboard.press('Tab')
  await settle()
  const ring = await page.evaluate(() => ({ ...window.kit.focusRing(), ring: window.kit.token('ring'), radius: getComputedStyle(document.activeElement).borderTopLeftRadius }))
  await shoot(six, 'kit-capsule-six-focused')
  await page.keyboard.press('Enter')
  const entered = await seen()
  await page.keyboard.press('Space')
  const spaced = await seen()
  await page.evaluate(() => document.activeElement?.blur())
  check('a press opens one in its place, as wide as its room, and the next closes it; and so do Enter and Space, with the focus kept',
    [rest, closed, spaced].every((each) => each.open === 'false' && !each.wide && !each.whole && each.others === 0) && [opened, entered].every((each) => each.open === 'true' && each.wide && each.whole && each.others === 1) && entered.focused && spaced.focused, JSON.stringify({ rest, opened, closed, entered, spaced }))
  check('focused by the keyboard, it draws the theme\'s ring of 3 inside its own edge, 3 to 1 against its fill', ring.style === 'solid' && ring.width === 3 && ring.offset === -3 && ring.colour === ring.ring && ring.contrast >= 3 && ring.radius === '28px', JSON.stringify(ring))

  // Words and marks, from pixels, whatever passes beneath: at rest, and with
  // the mouse on the capsule. A phone has no hover.
  const drawn = [...Object.keys(CLOSED), ...LONGS, 'long-name', ...Object.keys(OPEN).map((one) => `open-${one}`)].map((each) => state(`capsule-${each}`))
  for (const [how, at] of [['at rest', null], ...(mode.viewport.isMobile ? [] : [['under the pointer', pointedAt(kit, '[data-testid=capsule-control]')]])]) {
    const faint = []
    for (const [passing, over] of [['black', 'rgb(0, 0, 0)'], ['white', 'rgb(255, 255, 255)']]) {
      const found = await lowestOf(page, drawn, { over, at })
      faint.push(...found.problems.map((problem) => `over ${passing}, ${problem}`))
      console.log(`  panel-capsule, ${mode.name}: from pixels, ${how}, over ${passing} passing, the lowest words ${found.words.toFixed(2)} to 1, the lowest marks ${found.marks.toFixed(2)} to 1`)
    }
    check(`from pixels, ${how}, every word of a capsule, closed and open, keeps 4.5 to 1 and every mark 3 to 1, with black passing beneath it and with white`, faint.length === 0, faint.join(' | '))
  }
  await page.mouse.move(0, 0)
  await settle()

  if (!mode.viewport.isMobile) return
  const narrow = await atWidths(kit, async () => [
    ...await page.$eval(section, (root) => [...window.e2e.controls(root).problems, ...window.e2e.pastTheSide(root.querySelectorAll('*')), ...(document.documentElement.scrollWidth > window.innerWidth ? [`the page is ${document.documentElement.scrollWidth} wide`] : [])]),
    ...await page.$eval(state('capsule-long-name'), pairLook),
  ])
  check('at 320, 360, 390 and 430 wide, every control of a capsule is 44 by 44 at least, nothing runs past the side, and a pair\'s value is whole', narrow.length === 0, narrow.join(' | '))
}

// Runs in the page, on a closed capsule's state.
function closedLook(root, { over, main, tone, start, kept, corner }) {
  const { colour, themed } = window.e2e
  const problems = []
  const capsule = root.querySelector('[data-testid=panel-capsule]')
  const control = capsule.querySelector('[data-testid=capsule-control]')
  const style = getComputedStyle(capsule)
  const box = capsule.getBoundingClientRect()
  const say = (selector) => capsule.querySelector(selector)
  const isFill = tone.fill === 'popover'
  const strength = isFill ? parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--opacity-fill')) / 100 : 1
  // The fill's colour as the page computes it, let through by its strength.
  const canvas = new OffscreenCanvas(1, 1).getContext('2d', { willReadFrequently: true })
  const drawn = (fill) => {
    canvas.clearRect(0, 0, 1, 1)
    canvas.fillStyle = fill
    canvas.fillRect(0, 0, 1, 1)
    return [...canvas.getImageData(0, 0, 1, 1).data]
  }
  const [r, g, b] = drawn(colour(tone.fill))
  const found = drawn(style.backgroundColor)
  if ([r, g, b, strength * 255].some((value, at) => Math.abs(value - found[at]) > 3) || !(strength > 0.5)) problems.push(`its ground ${style.backgroundColor}, where it is ${[r, g, b]} at ${strength}`)
  if ([capsule, ...capsule.querySelectorAll('*')].some((each) => getComputedStyle(each).backdropFilter !== 'none' || getComputedStyle(each).filter !== 'none')) problems.push('it blurs something')
  // The theme's shadow-fill, which Tailwind writes into its class by the
  // elevation it is drawn through, after the shadows of nothing it sets
  // before one.
  const edge = themed('box-shadow', '--elevation-fill')
  if (!style.boxShadow.endsWith(`, ${edge}`) || !window.kit.shadowed(edge)) problems.push(`its edge ${style.boxShadow}, where it is ${edge}`)
  if (style.borderTopLeftRadius !== themed('border-top-left-radius', '--radius-panel') || Math.abs(box.height - 52) > 0.5) problems.push(`${box.height} tall, its corner ${style.borderTopLeftRadius}`)
  const line = (element, words, size, weight, ink) => {
    const look = getComputedStyle(element)
    if (element.textContent.trim() !== words || look.fontSize !== themed('font-size', `--text-${size}`) || look.fontWeight !== weight || look.color !== colour(ink)) problems.push(`"${element.textContent.trim()}" ${look.fontSize} ${look.fontWeight} ${look.color}, where it is "${words}" ${size} ${weight} ${ink}`)
  }
  line(say('[data-testid=capsule-over]'), over, 'xs', '400', tone.over)
  const [last, of = null] = [...main].reverse()
  if (last === null) {
    if (!say('[data-slot=skeleton]') || say('[data-testid=capsule-main]')) problems.push('no shape for its second line')
  } else line(say('[data-testid=capsule-main]'), last, 'control', '600', tone.words)
  if (Boolean(say('[data-testid=capsule-of]')) !== (of !== null)) problems.push(`what its second line is of: "${say('[data-testid=capsule-of]')?.textContent}"`)
  else if (of) line(say('[data-testid=capsule-of]'), of, 'control', '600', tone.words)
  if ((say('[data-testid=capsule-kept]')?.textContent.trim() ?? null) !== kept) problems.push(`it says it is not newer by "${say('[data-testid=capsule-kept]')?.textContent}"`)
  if (kept) line(say('[data-testid=capsule-kept]'), kept, 'xs', '400', 'destructive')
  const first = control.firstElementChild
  const at = first.getBoundingClientRect()
  const STARTS = { mark: '[data-testid=panel-mark]', monogram: '[data-slot=monogram]', picture: 'img', ring: '[data-slot=progress]', lost: '[data-testid=panel-picture-lost]' }
  if (!first.matches(STARTS[start]) && !first.querySelector(STARTS[start])) problems.push(`no ${start} at its start`)
  if (Math.abs(at.width - 36) > 0.5 || Math.abs(at.height - 36) > 0.5 || Math.abs(at.left - box.left - 8) > 0.5 || Math.abs(at.top - box.top - 8) > 0.5) problems.push(`at its start ${at.width} by ${at.height}, at ${at.left - box.left}, ${at.top - box.top}`)
  const small = first.querySelector('[data-testid=capsule-corner]')
  if ((small?.querySelector('[data-testid=panel-mark]')?.dataset.mark ?? null) !== corner) problems.push(`at its start's corner ${small?.innerHTML}`)
  if (small) {
    const [round, icon, look] = [small.getBoundingClientRect(), small.firstElementChild.getBoundingClientRect(), getComputedStyle(small)]
    if (Math.abs(round.width - 18) > 0.5 || Math.abs(round.height - 18) > 0.5 || Math.abs(round.right - at.right - 6) > 0.5 || Math.abs(round.bottom - at.bottom - 4) > 0.5 || Math.abs(icon.width - 12) > 0.5 || Math.abs(icon.left - round.left - 3) > 0.5 || Math.abs(icon.top - round.top - 3) > 0.5) problems.push(`the mark at its corner ${icon.width} in ${round.width}, ${round.right - at.right} and ${round.bottom - at.bottom} past it`)
    if (look.color !== colour('primary-text') || look.backgroundColor !== colour('popover') || parseFloat(look.borderTopLeftRadius) < 9) problems.push(`the mark at its corner ${look.color} on ${look.backgroundColor}, its corner ${look.borderTopLeftRadius}`)
  }
  if (start === 'mark' && getComputedStyle(first).color !== colour(tone.mark)) problems.push(`its mark ${getComputedStyle(first).color}`)
  if (start === 'picture' && !(first.querySelector('img').naturalWidth > 0)) problems.push('its picture is not drawn')
  const words = say('[data-testid=capsule-lines]').getBoundingClientRect()
  const room = root.parentElement.getBoundingClientRect().width - 8
  if (Math.abs(words.left - at.right - 10) > 0.5) problems.push(`its words ${words.left - at.right} after them`)
  if (box.width < room - 1 && Math.abs(box.right - words.right - 18) > 0.5) problems.push(`it ends ${box.right - words.right} after its words`)
  return problems
}

// Runs in the page, on a closed capsule whose words are too long for it.
function longLook(root) {
  const problems = []
  const capsule = root.querySelector('[data-testid=panel-capsule]')
  if (capsule.getBoundingClientRect().width > root.getBoundingClientRect().width - 7.5) problems.push('wider than its room')
  for (const each of ['over', 'main']) {
    const line = capsule.querySelector(`[data-testid=capsule-${each}]`)
    const style = getComputedStyle(line)
    if (line.scrollWidth <= line.clientWidth || style.textOverflow !== 'ellipsis' || line.getBoundingClientRect().height > 21) problems.push(`its ${each} line ${line.clientWidth} of ${line.scrollWidth}, ${style.textOverflow}`)
  }
  return problems
}

// Runs in the page, on a closed capsule whose pair's name is too long for
// it: the name cut, and the value whole after it.
function pairLook(root) {
  const problems = []
  const [name, value] = ['of', 'main'].map((each) => root.querySelector(`[data-testid=capsule-${each}]`))
  if (!name) return ['it says nothing of what its value is']
  if (name.scrollWidth <= name.clientWidth || getComputedStyle(name).textOverflow !== 'ellipsis') problems.push(`its name ${name.clientWidth} of ${name.scrollWidth}`)
  const range = document.createRange()
  range.selectNodeContents(value)
  if (range.getBoundingClientRect().width > value.getBoundingClientRect().width + 0.02) problems.push(`its value ${value.getBoundingClientRect().width} of ${range.getBoundingClientRect().width}`)
  if (value.getBoundingClientRect().left < name.getBoundingClientRect().right + 3.5) problems.push('its value on its name')
  return problems
}

// Runs in the page, on an open capsule's state.
function openLook(root, { blocks, mark, kept }) {
  const { colour, themed } = window.e2e
  const problems = []
  const capsule = root.querySelector('[data-testid=panel-capsule]')
  const control = capsule.querySelector('[data-testid=capsule-control]')
  const whole = capsule.querySelector('[data-testid=capsule-whole]')
  const box = capsule.getBoundingClientRect()
  if (Math.abs(box.width - root.getBoundingClientRect().width + 8) > 0.5) problems.push(`${box.width} wide`)
  if (!/\b0?\.\d+\)$/.test(getComputedStyle(capsule).backgroundColor)) problems.push(`its ground ${getComputedStyle(capsule).backgroundColor}`)
  const title = control.querySelector('bdi')
  if (getComputedStyle(title).fontWeight !== '600' || getComputedStyle(title).fontSize !== themed('font-size', '--text-control') || getComputedStyle(title).color !== colour('popover-foreground')) problems.push(`its title ${getComputedStyle(title).fontSize} ${getComputedStyle(title).color}`)
  if (getComputedStyle(control.firstElementChild).color !== colour(mark) || !control.firstElementChild.querySelector('[data-testid=panel-mark]')) problems.push(`its mark ${getComputedStyle(control.firstElementChild).color}`)
  if ((control.querySelector('[data-testid=capsule-kept]')?.textContent.trim() ?? null) !== kept) problems.push('why it is not newer')
  const chevron = control.lastElementChild.getBoundingClientRect()
  if (control.lastElementChild.localName !== 'svg' || Math.abs(box.right - chevron.right - 16) > 0.5) problems.push(`its chevron ${box.right - chevron.right} from its side`)
  const drawn = [...whole.children].filter((each) => /^block-/.test(each.dataset.slot ?? ''))
  if (drawn.length !== blocks || (!blocks && !whole.querySelector('[data-slot=skeleton]'))) problems.push(`${drawn.length} blocks`)
  if (whole.getBoundingClientRect().top < control.getBoundingClientRect().bottom - 0.5) problems.push('the panel under its title')
  // Every hairline inside a block is seen on the fill.
  for (const line of whole.querySelectorAll('*')) {
    const style = getComputedStyle(line)
    if (parseFloat(style.borderBottomWidth) > 0 && style.borderBottomColor !== colour('border')) problems.push(`a hairline of ${style.borderBottomColor}`)
  }
  return problems
}
