// The kit's display page, kit/pages/display.vue, driven by e2e/kit.mjs in
// each of its modes. Each look is read from computed style and from the
// boxes drawn, against the theme: its colours by kit.token, and its other
// values by the computed value of the token itself, read once per mode, so
// that a look is held to the theme and not to a number written here, but
// for the sizes the boards draw that no token names. What a part's words
// say is held only where a screen reader would hear it otherwise.

import { fileURLToPath } from 'node:url'

// The agent's photo, for the page's photo states: a drawn placeholder
// beside this module, served at the path every portrait asks it by.
export const fixtures = {
  files: {
    '/api/agent-photo': { type: 'image/svg+xml', path: fileURLToPath(new URL('./display-photo.svg', import.meta.url)) },
  },
}

// Each portrait's size, and its width as A draws it, in points.
const PORTRAITS = { top: 36, settings: 96, opening: 96, names: 112, dialog: 112, request: 28 }

// The version of the page's photo that failed to load, as the store notes it.
const FAILED = 'b'.repeat(32)

// Each seal: its state, whether it stands on its tile, and its ink, by the
// theme's names.
const SEALS = [
  { state: 'seal-tile', tile: true, ink: 'app-mark' },
  { state: 'seal-line', tile: false, ink: 'app-mark' },
  { state: 'seal-line-warning', tile: false, ink: 'warning' },
]

// Each alert: its state, the role the page gives it, and its fill, its
// edge (none where it is clear) and its icon's colour, by the theme's names.
const ALERTS = [
  { state: 'alert-default', role: 'status', fill: 'card', edge: 'border', icon: 'muted-foreground' },
  { state: 'alert-destructive', role: 'alert', fill: 'destructive-subtle', edge: null, icon: 'destructive' },
  { state: 'alert-warning', role: 'status', fill: 'warning-subtle', edge: null, icon: 'warning' },
  { state: 'alert-quiet', role: 'note', fill: 'sunken', edge: 'border-subtle', icon: 'muted-foreground' },
  { state: 'alert-note', role: 'note', fill: 'destructive-subtle', edge: null, icon: 'destructive' },
  { state: 'alert-action', role: 'alert', fill: 'destructive-subtle', edge: null, icon: 'destructive' },
]

// Each badge: its state, and its fill and words, by the theme's names.
const BADGES = [
  { state: 'badge-default', fill: 'primary-subtle', words: 'primary-text' },
  { state: 'badge-warning', fill: 'warning-subtle', words: 'warning' },
  { state: 'badge-destructive', fill: 'destructive-subtle', words: 'destructive' },
  { state: 'badge-quiet', fill: 'muted', words: 'muted-foreground' },
]

// Each meter: its state, the percentage it reads out, or null for none,
// what it says, how much of it is drawn filled, in percent, and its name
// where its label is short for one.
const RINGS = [
  { state: 'meter-ring-0', value: 0, says: '0%', filled: 0 },
  { state: 'meter-ring-half', value: 50, says: '50%', filled: 50 },
  { state: 'meter-ring-near-full', value: 94, says: '94%', filled: 94 },
  { state: 'meter-ring-full', value: 100, says: '100%', filled: 100 },
  { state: 'meter-ring-warn', value: 50, says: '50%', filled: 50, warn: true },
  { state: 'meter-ring-none', value: null, says: 'Nothing yet', filled: 0 },
  { state: 'meter-ring-named', value: 50, says: '50%', filled: 50, name: 'A share by name' },
  { state: 'meter-ring-named-none', value: null, says: 'Nothing yet', filled: 0, name: 'A share by name' },
]
const BARS = [
  { state: 'meter-bar-0', value: 0, says: '0%', filled: 0 },
  { state: 'meter-bar-half', value: 50, says: '50%', filled: 50 },
  { state: 'meter-bar-near-full', value: 94, says: '94%', filled: 94 },
  { state: 'meter-bar-full', value: 100, says: '100%', filled: 100 },
  { state: 'meter-bar-warn', value: 50, says: '50%', filled: 50, warn: true },
  { state: 'meter-bar-under-one', value: 0, says: 'Under 1%', filled: 1 },
  { state: 'meter-bar-none', value: null, says: 'Nothing yet', filled: 0 },
]
// Each progress: its state, and how much of it has gone, in percent.
const PROGRESS = [
  { state: 'progress-0', value: 0 },
  { state: 'progress-half', value: 50 },
  { state: 'progress-full', value: 100 },
]
const PROGRESS_LABEL = 'A thing on its way'

// Each spinner: its state, and whether words follow it in its line.
const SPINNERS = [
  { state: 'spinner-default', words: false },
  { state: 'spinner-words', words: true },
]

const RING_LABEL = 'Share'
const BAR_LABEL = 'A share'

// Each collapsible: its state, whether it stands open at rest, and the
// colour its chevron takes, by the theme's names: the trigger's words' own,
// or the grey the page gives a child's.
const COLLAPSIBLES = [
  { state: 'collapsible-closed', open: false, chevron: 'foreground' },
  { state: 'collapsible-open', open: true, chevron: 'foreground' },
  { state: 'collapsible-child', open: false, chevron: 'muted-foreground' },
]

// Each section that opens and closes: its state, whether it stands open at
// rest, its heading's level, and how many groups it holds.
const SECTIONS = [
  { state: 'collapsible-section-closed', open: false, level: 2, groups: 1 },
  { state: 'collapsible-section-open', open: true, level: 3, groups: 2 },
]

// Each list of items, and whether its rows are of plain words, level with
// their middle, or a title and its lines, level with their top.
const ITEMS = [
  { state: 'item-actions', words: false },
  { state: 'item-words', words: true },
  { state: 'item-plain', words: false },
  { state: 'item-link', words: false },
]

export default async function display(kit) {
  const { page, check, state, press, tabTo, settle, shoot, section } = kit
  const theme = await page.evaluate(themeValues)

  for (const each of ['card-default', 'card-groups', 'card-sections']) {
    const problems = await page.$eval(state(each), cardLook, theme)
    check(`${each}: the card's surface, a hairline on all four sides, A's corner, its groups padded and split by hairlines, each title over its grey line`, problems.length === 0, problems.join(' | '))
  }
  // A card drawn as a fieldset, as the content a collapsible opens, whose
  // slot is the collapsible's there: read by its element, its look and its
  // role.
  const fieldsetLook = await page.$eval(state('card-fieldset'), cardLook, theme, 'fieldset')
  const fieldset = await page.$eval(state('card-fieldset'), (holder) => {
    const card = holder.querySelector('fieldset')
    const split = [...card.children].slice(0, -1).filter((child) => ['Top', 'Bottom'].some((side) => getComputedStyle(child)[`border${side}Width`] !== '0px'))
    return { split: split.map((child) => child.localName) }
  })
  const spoken = await page.accessibility.snapshot({ root: await page.$(`${state('card-fieldset')} fieldset`), interestingOnly: false })
  check('card-fieldset: a card drawn as a fieldset under a collapsible\'s content has the card\'s surface, a hairline on all four sides and A\'s corner, is a group named by its legend, and what it holds of its own is split by no hairline',
    fieldsetLook.length === 0 && fieldset.split.length === 0 && spoken?.role === 'group' && spoken?.name === 'A group of choices', JSON.stringify({ look: fieldsetLook, ...fieldset, role: spoken?.role, name: spoken?.name }))
  const sections = await page.$eval(state('card-sections'), sectionsSay)
  check('card-sections: each group a section named by its title, a heading of the third level, and its line a paragraph', sections.length === 0, sections.join(' | '))

  for (const badge of BADGES) {
    const problems = await page.$eval(state(badge.state), badgeLook, { ...badge, theme })
    check(`${badge.state}: a pill 20 tall in its tone, its words and its icon at A's small sizes`, problems.length === 0, problems.join(' | '))
  }

  for (const alert of ALERTS) {
    const problems = await page.$eval(state(alert.state), alertLook, alert)
    check(`${alert.state}: a band with the role ${alert.role}, on its fill and edged on all four sides as its tone is, A's corner and padding, its icon of A's small size in its tone, its words in the text's colour`, problems.length === 0, problems.join(' | '))
  }

  // The collapsibles: the plain trigger's target, and each opened and
  // closed by a press, by Enter and by Space, its focus drawn as the
  // theme's ring, which meets nothing of what it opens.
  const target = await page.$eval(`${state('collapsible-closed')} [data-slot=collapsible-trigger]`, (trigger, values) => {
    const style = getComputedStyle(trigger)
    return { minWidth: style.minWidth, minHeight: style.minHeight, target: values.target }
  }, theme)
  check('collapsible-closed: its trigger a control of the target\'s least height and width', target.minWidth === target.target && target.minHeight === target.target, JSON.stringify(target))
  const child = await page.$eval(`${state('collapsible-child')} [data-slot=collapsible-trigger]`, (trigger) => ({
    display: getComputedStyle(trigger).display,
    chevron: Boolean(trigger.querySelector('[data-slot=collapsible-chevron]')),
  }))
  check('collapsible-child: the child given as the trigger keeps its own layout and holds its chevron', child.display === 'flex' && child.chevron, JSON.stringify(child))

  for (const { state: each, open, chevron } of COLLAPSIBLES) {
    const trigger = `${state(each)} [data-slot=collapsible-trigger]`
    const drawn = await page.$eval(state(each), chevronLook, { colour: chevron, theme, plain: each !== 'collapsible-child' })
    check(`${each}: its chevron of A's small size in ${chevron === 'foreground' ? 'its words\' colour' : 'grey'}${each === 'collapsible-child' ? '' : ', its box 8 from its words\' box'}`, drawn.length === 0, drawn.join(' | '))

    const rest = await openness(page, state(each))
    check(`${each}: at rest, ${open ? 'open, its chevron turned up and its content shown' : 'closed, its chevron down and its content hidden'}`, drawnAs(rest, open), JSON.stringify(rest))

    await press(trigger)
    const pressed = await openness(page, state(each))
    if (!open) await shoot(state(each), `kit-${each}-opened`)
    await press(trigger)
    const again = await openness(page, state(each))
    check(`${each}: a press ${open ? 'closes' : 'opens'} it and a second ${open ? 'opens' : 'closes'} it, its chevron and its content with it`,
      drawnAs(pressed, !open) && drawnAs(again, open), `pressed ${JSON.stringify(pressed)}, again ${JSON.stringify(again)}`)

    await tabTo(trigger)
    await settle()
    const ring = await page.evaluate(() => ({ ...window.kit.focusRing(), ring: window.kit.token('ring') }))
    check(`${each}: focused by the keyboard, it draws the theme's ring, 3 to 1 against what is behind it`,
      ring.style !== 'none' && ring.width >= 2 && ring.colour === ring.ring && ring.contrast >= 3, JSON.stringify(ring))
    await shoot(state(each), `kit-${each}-focused`)
    await page.keyboard.press('Enter')
    await settle()
    const entered = await openness(page, state(each))
    const clearOpen = await page.$eval(state(each), ringClear)
    if (!open) await shoot(state(each), `kit-${each}-opened-focused`)
    await page.keyboard.press('Space')
    await settle()
    const spaced = await openness(page, state(each))
    const clearAgain = await page.$eval(state(each), ringClear)
    check(`${each}: Enter ${open ? 'closes' : 'opens'} it and Space ${open ? 'opens' : 'closes'} it again, the focus kept on it`,
      drawnAs(entered, !open) && drawnAs(spaced, open) && entered.focused && spaced.focused, `Enter ${JSON.stringify(entered)}, Space ${JSON.stringify(spaced)}`)
    const met = [...(open ? clearAgain : clearOpen)]
    check(`${each}: open and focused by the keyboard, its ring meets nothing drawn of what it opens`, met.length === 0, met.join(' | '))
    await page.evaluate(() => document.activeElement?.blur())
  }

  // The sections that open and close: a card, named by its heading, whose
  // button is described by the line under it; opened and closed by a press
  // anywhere on its head, by Enter and by Space, its focus drawn as the
  // theme's ring round the whole head; closed by a press that moves no
  // focus, as Safari's does, the focus on its head all the same; and moving
  // as it opens and closes, but not under reduced motion.
  for (const { state: each, open, level, groups } of SECTIONS) {
    const root = `${state(each)} [data-slot=collapsible]`
    const spoken = await page.accessibility.snapshot({ root: await page.$(root), interestingOnly: false })
    const heading = found(spoken, 'heading')
    const button = found(heading, 'button')
    check(`${each}: a section named by its heading, of level ${level}, whose button is ${open ? 'expanded' : 'collapsed'} and described by its line`,
      spoken?.role === 'region' && spoken.name === 'A section' && heading?.name === 'A section' && heading.level === level && button?.name === 'A section' && button.description === 'A line about what the section holds.' && Boolean(button.expanded) === open,
      JSON.stringify({ region: [spoken?.role, spoken?.name], heading: [heading?.name, heading?.level], button: [button?.name, button?.description, button?.expanded] }))

    const drawn = [...(await page.$eval(state(each), cardLook, theme, '[data-slot=collapsible]')), ...(await page.$eval(state(each), sectionLook, { theme, open, groups }))]
    check(`${each}: the card's surface, edge and corner, its heading and its grey line over what it holds, split by hairlines, its chevron at the icon's size in grey`, drawn.length === 0, drawn.join(' | '))

    const rest = await openness(page, state(each))
    await press(`${state(each)} [data-slot=collapsible-section-says]`)
    const pressed = await openness(page, state(each))
    if (!open) await shoot(state(each), `kit-${each}-opened`)
    await press(`${state(each)} [data-slot=collapsible-section-says]`)
    const again = await openness(page, state(each))
    check(`${each}: ${open ? 'open' : 'closed'} at rest, and turned by a press on its line and back by a second, its chevron and its content with it`,
      drawnAs(rest, open) && drawnAs(pressed, !open) && drawnAs(again, open), JSON.stringify({ rest, pressed, again }))

    await tabTo(`${state(each)} [data-slot=collapsible-trigger]`)
    await settle()
    const ring = await page.$eval(state(each), headRing)
    check(`${each}: focused by the keyboard, it draws the theme's ring of 3 round its whole head`, ring.length === 0, ring.join(' | '))
    await shoot(state(each), `kit-${each}-focused`)
    await page.keyboard.press('Enter')
    await settle()
    const entered = await openness(page, state(each))
    await page.keyboard.press('Space')
    await settle()
    const spaced = await openness(page, state(each))
    check(`${each}: Enter ${open ? 'closes' : 'opens'} it and Space ${open ? 'opens' : 'closes'} it again, the focus kept on it`,
      drawnAs(entered, !open) && drawnAs(spaced, open) && entered.focused && spaced.focused, JSON.stringify({ entered, spaced }))
    await page.evaluate(() => document.activeElement?.blur())

    const moved = {}
    for (const motion of ['no-preference', 'reduce']) {
      await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: kit.mode.scheme }, { name: 'prefers-reduced-motion', value: motion }])
      moved[motion] = await page.$eval(state(each), pressedTwice)
    }
    await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: kit.mode.scheme }])
    const closing = moved['no-preference'].find((press) => !press.open)
    check(`${each}: closed by a press that moves no focus, it has the focus on its head, with no ring`, closing.focused && !closing.ringed, JSON.stringify(closing))
    check(`${each}: it moves as it opens and closes, and under reduced motion nothing of it does`,
      moved['no-preference'].every((press) => press.moving > 0) && moved.reduce.every((press) => press.moving === 0), JSON.stringify(moved))
    await page.evaluate(() => document.activeElement?.blur())
  }

  for (const item of ITEMS) {
    const problems = await page.$eval(state(item.state), itemLook, { ...item, theme })
    check(`${item.state}: a list of rows, the first with no top, the rest split by hairlines, ${item.words ? 'each row\'s plain words in the text\'s colour, its action at its end level with their middle' : 'each title over its grey line, its actions at its end level with its top'}`,
      problems.length === 0, problems.join(' | '))
  }

  // A link in an item's line: the link's green, and the same under the
  // pointer where there is one; its box 44 tall in a line of 20.
  const link = `${state('item-link')} [data-slot=item-description] a`
  const atRest = await page.$eval(link, linkLook)
  let pointed = atRest
  if (!kit.mode.viewport.hasTouch) {
    await page.hover(link)
    pointed = await page.$eval(link, linkLook)
    await page.mouse.move(0, 0)
  }
  const green = await page.evaluate(() => window.kit.token('primary-text'))
  check("item-link: its link underlined in the link's green, under the pointer too, its box 44 tall in its line of 20",
    [atRest, pointed].every((each) => each.colour === green && each.underlined && each.box === 44 && each.line === 20), JSON.stringify({ atRest, pointed, green }))

  // A row that is a link: from the row's start to its action, at least the
  // least target tall, its words in the text's colour and not underlined,
  // the card's corner; the last, which leads nowhere, drawn as they are and
  // no link; and focused by the keyboard, the theme's ring drawn
  // inside the row, so that the card's edge leaves it whole.
  const rowLinks = await page.$eval(state('item-row-link'), rowLinkLook)
  check('item-row-link: each row a link, but the last, which leads nowhere, from its start to its action, at least 44 tall, its words in the text\'s colour and not underlined, with the card\'s corner',
    rowLinks.length === 0, rowLinks.join(' | '))
  await tabTo(`${state('item-row-link')} [data-slot=item-link]`)
  await settle()
  const ring = await page.$eval(`${state('item-row-link')} [data-slot=item-link]`, (link) => {
    const style = getComputedStyle(link)
    return { focused: document.activeElement === link, style: style.outlineStyle, width: style.outlineWidth, colour: style.outlineColor, offset: style.outlineOffset, ring: window.kit.token('ring') }
  })
  check("item-row-link: focused by the keyboard, it draws the theme's ring of 3 inside its edge, 3 in from it",
    ring.focused && ring.style === 'solid' && ring.width === '3px' && ring.colour === ring.ring && ring.offset === '-3px', JSON.stringify(ring))
  await shoot(state('item-row-link'), 'kit-item-row-link-focused')
  await page.evaluate(() => document.activeElement?.blur())

  for (const [size, width] of Object.entries(PORTRAITS)) {
    for (const photo of [false, true]) {
      const each = `portrait-${size}${photo ? '-photo' : ''}`
      const problems = await page.$eval(state(each), portraitLook, { width, photo })
      check(`${each}: a circle ${width} wide that clips, the hairline of ink over its edge, ${photo ? 'the photo the stub serves drawn whole in it' : 'the niche and its initial'}`,
        problems.length === 0, problems.join(' | '))
    }
  }

  // A photo that failed to load, as the store notes it: the niche and its
  // initial, and no request for it.
  const failed = await page.$eval(state('portrait-failed'), portraitLook, { width: PORTRAITS.top, photo: false })
  const asked = await page.evaluate((version) => performance.getEntriesByType('resource').filter((entry) => entry.name.includes(`v=${version}`)).length, FAILED)
  check('portrait-failed: a photo that failed to load, as the store notes it, drawn as the niche and its initial, and asked for no more', failed.length === 0 && asked === 0, [...failed, `asked for ${asked} times`].join(' | '))

  for (const seal of SEALS) {
    const problems = await page.$eval(state(seal.state), sealLook, seal)
    const where = seal.tile ? 'on its tile, a square of 40 in the App’s edge at A’s corner, the mark at the icon’s size in its middle' : 'in a line of small words, at the small icon’s size, before the words and standing on their foot'
    check(`${seal.state}: the App's seal ${where}, in ${seal.ink}`,
      problems.length === 0, problems.join(' | '))
  }

  // The meters: named by their labels, or by the name a label is short for,
  // in Chrome's accessibility tree, then each one's values and what it
  // draws.
  const cdp = await page.createCDPSession()
  const { result } = await cdp.send('Runtime.evaluate', { expression: `document.querySelector(${JSON.stringify(section)})` })
  const { nodes } = await cdp.send('Accessibility.queryAXTree', { objectId: result.objectId, role: 'meter' })
  await cdp.detach()
  const named = nodes.map((node) => node.name?.value ?? '')
  const meant = [...RINGS.filter((ring) => ring.value !== null).map((ring) => ring.name ?? RING_LABEL), ...BARS.filter((bar) => bar.value !== null).map(() => BAR_LABEL)]
  check('every meter with a share is a meter named by its label, or by the name it is short for, and none without one', JSON.stringify(named) === JSON.stringify(meant), `named ${JSON.stringify(named)}`)
  for (const ring of RINGS) {
    const said = await page.$eval(state(ring.state), meterSays, { ...ring, label: RING_LABEL })
    const looked = await page.$eval(state(ring.state), ringLook, { ...ring, theme })
    const problems = [...said, ...looked]
    check(`${ring.state}: ${ring.value === null ? `no meter, ${ring.name ? 'its name and ' : ''}its words heard and not drawn` : `a meter at ${ring.value} of 100`}, a ring 14 wide from the top, its stroke 3, its words 4 from it, filled to ${ring.filled}${ring.warn ? ' in amber' : ''}`,
      problems.length === 0, problems.join(' | '))
  }
  for (const bar of BARS) {
    const said = await page.$eval(state(bar.state), meterSays, { ...bar, label: BAR_LABEL })
    const looked = await page.$eval(state(bar.state), barLook, bar)
    const problems = [...said, ...looked]
    check(`${bar.state}: ${bar.value === null ? 'no meter, its words heard alone' : `a meter at ${bar.value} of 100`}, a bar 6 tall filled to ${bar.filled}${bar.warn ? ' in amber' : ''}`,
      problems.length === 0, problems.join(' | '))
  }

  // The spinner: alone, and before words as the memory's line holds it,
  // turning, and still once the system asks for reduced motion.
  for (const each of SPINNERS) {
    const drawn = await page.$eval(state(each.state), spinnerLook, { ...each, theme })
    const turning = await page.$eval(state(each.state), spinnerTurns)
    check(`${each.state}: an arc of the meter's colour on its track, 14 wide, its stroke 2.5 with round ends, hidden from a screen reader${each.words ? ', 4 before its words and within their line' : ''}, and turning`,
      drawn.length === 0 && turning.length === 0, [...drawn, ...turning].join(' | '))
  }
  await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: kit.mode.scheme }, { name: 'prefers-reduced-motion', value: 'reduce' }])
  await settle()
  for (const each of SPINNERS) {
    const still = await page.$eval(state(each.state), spinnerStill)
    check(`${each.state}: still under reduced motion`, still.length === 0, still.join(' | '))
  }
  await shoot(state('spinner-default'), 'kit-spinner-default-reduced-motion')
  await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: kit.mode.scheme }])
  await settle()

  // The progress: a progress bar named by its label in Chrome's
  // accessibility tree, at its value, and a ring of the spinner's size and
  // stroke, filled to its value in the meter's colour from the top.
  const progressTree = await page.createCDPSession()
  const progressRoot = await progressTree.send('Runtime.evaluate', { expression: `document.querySelector(${JSON.stringify(section)})` })
  const { nodes: bars } = await progressTree.send('Accessibility.queryAXTree', { objectId: progressRoot.result.objectId, role: 'progressbar' })
  await progressTree.detach()
  const barsSaid = bars.map((node) => [node.name?.value ?? '', node.properties?.find((each) => each.name === 'valuetext')?.value?.value ?? null])
  check('every progress is a progress bar named by its label', JSON.stringify(barsSaid.map(([name]) => name)) === JSON.stringify(PROGRESS.map(() => PROGRESS_LABEL)), JSON.stringify(barsSaid))
  for (const each of PROGRESS) {
    const problems = await page.$eval(state(each.state), progressLook, each)
    check(`${each.state}: a progress bar at ${each.value} of 100, a ring 14 wide from the top on its track, its stroke 2.5 with round ends, filled to ${each.value} in the meter's colour`,
      problems.length === 0, problems.join(' | '))
  }

  const marks = await page.$eval(section, marksLook, theme)
  check('the marks: each pill\'s fill, face, corner and size against the words round it, a subject\'s among them', marks.length === 0, marks.join(' | '))

  await page.evaluate(() => window.scrollTo(0, 0))
}

// Runs in the page: the theme's values other than its colours, each
// computed from its token on an element of the page's own, removed after.
function themeValues() {
  const probe = document.createElement('i')
  probe.style.display = 'block'
  document.body.append(probe)
  const read = (property, token) => {
    probe.style.setProperty(property, `var(${token})`)
    return getComputedStyle(probe).getPropertyValue(property)
  }
  const values = {
    target: read('width', '--spacing-target'),
    icon: read('width', '--spacing-icon-sm'),
    wholeIcon: read('width', '--spacing-icon'),
    cardCorner: read('border-top-left-radius', '--radius-card'),
    bandCorner: read('border-top-left-radius', '--radius-md'),
    markCorner: read('border-top-left-radius', '--radius-xs'),
    pillCorner: read('border-top-left-radius', '--radius-full'),
    small: read('font-size', '--text-xs'),
    line: read('font-size', '--text-sm'),
    lineHeight: read('line-height', '--text-sm--line-height'),
    base: read('font-size', '--text-base'),
    heading: read('font-size', '--text-xl'),
    mono: read('font-family', '--font-mono'),
    sans: read('font-family', '--font-sans'),
    gap: read('width', '--spacing'),
  }
  probe.remove()
  return values
}

// What a collapsible's state shows: whether its trigger says it is open,
// its content is drawn, its chevron is turned, and the focus is on it.
function openness(page, where) {
  return page.$eval(where, (state) => {
    const trigger = state.querySelector('[data-slot=collapsible-trigger]')
    const content = state.querySelector('[data-slot=collapsible-content]')
    const chevron = trigger.querySelector('[data-slot=collapsible-chevron]')
    return {
      expanded: trigger.getAttribute('aria-expanded'),
      shown: Boolean(content && !window.e2e.unseen(content) && content.getBoundingClientRect().height > 0),
      turned: getComputedStyle(chevron).rotate,
      focused: document.activeElement === trigger,
    }
  })
}

// Whether a collapsible is drawn open, or closed.
function drawnAs(seen, open) {
  return open
    ? seen.expanded === 'true' && seen.shown && seen.turned === '180deg'
    : seen.expanded === 'false' && !seen.shown && seen.turned === 'none'
}

// Runs in the page, on a section's state: its head pressed twice with no
// pointer and no key, so that the browser moves no focus; and after each
// press whether it is open, how much of it is moving, and, once it has come
// to rest, whether its head has the focus and draws a ring for it.
async function pressedTwice(state) {
  const section = state.querySelector('[data-slot=collapsible]')
  const head = section.querySelector('[data-slot=collapsible-trigger]')
  const frame = () => new Promise((resolve) => requestAnimationFrame(resolve))
  const presses = []
  for (let press = 0; press < 2; press += 1) {
    document.activeElement?.blur()
    head.click()
    await frame()
    await frame()
    const moving = section.getAnimations({ subtree: true }).length
    await window.kit.settle()
    presses.push({ open: head.getAttribute('aria-expanded') === 'true', moving, focused: document.activeElement === head, ringed: getComputedStyle(head, '::after').outlineStyle !== 'none' })
  }
  return presses
}

// Runs in the page, on a collapsible's state: its chevron's size and
// colour, and, beside a trigger's own words, the room between their boxes.
function chevronLook(state, meant) {
  const kit = window.kit
  const problems = []
  const trigger = state.querySelector('[data-slot=collapsible-trigger]')
  const chevron = trigger.querySelector('[data-slot=collapsible-chevron]')
  const box = chevron.getBoundingClientRect()
  const icon = parseFloat(meant.theme.icon)
  if (Math.abs(box.width - icon) > 0.5 || Math.abs(box.height - icon) > 0.5) problems.push(`its chevron ${box.width} by ${box.height}`)
  if (getComputedStyle(chevron).color !== kit.token(meant.colour)) problems.push(`its chevron in ${getComputedStyle(chevron).color}`)
  if (meant.plain) {
    const words = [...trigger.childNodes].find((node) => node.nodeType === Node.TEXT_NODE && node.textContent.trim())
    const range = document.createRange()
    range.selectNodeContents(words)
    const between = box.left - range.getBoundingClientRect().right
    if (Math.abs(between - 8) > 0.5) problems.push(`its chevron ${between.toFixed(2)} from its words`)
  }
  return problems
}

// Runs in the page, on a collapsible's state, open, with its trigger
// focused: what is drawn of what the trigger opens, its words and every
// part of it with a fill or an edge, inside the box of the ring.
function ringClear(state) {
  const kit = window.kit
  const trigger = state.querySelector('[data-slot=collapsible-trigger]')
  const content = state.querySelector('[data-slot=collapsible-content]')
  if (document.activeElement !== trigger || !content) return ['not open and focused']
  const ring = kit.focusRing()
  const out = ring.offset + ring.width
  const at = trigger.getBoundingClientRect()
  const box = { left: at.left - out, top: at.top - out, right: at.right + out, bottom: at.bottom + out }
  const meets = (each) => each.width > 0 && each.height > 0 && each.left < box.right && each.right > box.left && each.top < box.bottom && each.bottom > box.top
  const found = []
  const walker = document.createTreeWalker(content, NodeFilter.SHOW_TEXT)
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    if (!node.textContent.trim()) continue
    const range = document.createRange()
    range.selectNodeContents(node)
    for (const each of range.getClientRects()) if (meets(each)) found.push(`"${node.textContent.trim().slice(0, 20)}" from ${each.top.toFixed(2)}, the ring to ${box.bottom.toFixed(2)}`)
  }
  for (const element of [content, ...content.querySelectorAll('*')]) {
    const style = getComputedStyle(element)
    const drawn = kit.parse(style.backgroundColor).a > 0 || ['Top', 'Right', 'Bottom', 'Left'].some((side) => parseFloat(style[`border${side}Width`]) > 0)
    if (drawn && meets(element.getBoundingClientRect())) found.push(`${element.localName} from ${element.getBoundingClientRect().top.toFixed(2)}, the ring to ${box.bottom.toFixed(2)}`)
  }
  return found
}

// The first of a tree of what a screen reader is given that has the role.
function found(tree, role) {
  if (!tree) return null
  if (tree.role === role) return tree
  for (const child of tree.children ?? []) {
    const each = found(child, role)
    if (each) return each
  }
  return null
}

// Runs in the page, on the state of a section that opens and closes: what
// is not drawn as it is meant to be of its head, and of what it holds.
function sectionLook(state, { theme, open, groups }) {
  const kit = window.kit
  const problems = []
  const words = (element) => {
    const style = getComputedStyle(element)
    return `${style.fontSize} ${style.fontWeight} ${style.color}`
  }
  const heading = words(state.querySelector('[data-slot=collapsible-trigger]'))
  if (heading !== `${theme.heading} 600 ${kit.token('foreground')}`) problems.push(`its heading ${heading}`)
  const line = words(state.querySelector('[data-slot=collapsible-section-says]'))
  if (line !== `${theme.line} 400 ${kit.token('muted-foreground')}`) problems.push(`its line ${line}`)
  const chevron = state.querySelector('[data-slot=collapsible-chevron]')
  const box = chevron.getBoundingClientRect()
  if (Math.abs(box.width - parseFloat(theme.wholeIcon)) > 0.5) problems.push(`its chevron ${box.width} wide`)
  if (getComputedStyle(chevron).color !== kit.token('muted-foreground')) problems.push(`its chevron in ${getComputedStyle(chevron).color}`)
  const held = [...state.querySelectorAll('[data-slot=card-content]')]
  if (held.length !== groups) problems.push(`${held.length} groups`)
  if (!open) return problems
  const hairline = `1px solid ${kit.token('border-subtle')}`
  const edge = (element, side) => {
    const style = getComputedStyle(element)
    return `${style[`border${side}Width`]} ${style[`border${side}Style`]} ${style[`border${side}Color`]}`
  }
  if (edge(held[0].parentElement, 'Top') !== hairline) problems.push(`what it holds edged ${edge(held[0].parentElement, 'Top')} at its top`)
  held.slice(0, -1).forEach((group, at) => {
    if (edge(group, 'Bottom') !== hairline) problems.push(`group ${at + 1} closed by ${edge(group, 'Bottom')}`)
  })
  return problems
}

// Runs in the page, on the state of a section whose button has the focus:
// what is not drawn as the theme's ring round its whole head.
function headRing(state) {
  const button = state.querySelector('[data-slot=collapsible-trigger]')
  const head = state.querySelector('[data-slot=collapsible-section-head]').getBoundingClientRect()
  const ring = getComputedStyle(button, '::after')
  const problems = []
  if (document.activeElement !== button) problems.push('not focused')
  if (ring.outlineStyle !== 'solid' || ring.outlineWidth !== '3px' || ring.outlineColor !== window.kit.token('ring')) problems.push(`its ring ${ring.outlineWidth} ${ring.outlineStyle} ${ring.outlineColor}`)
  if (Math.abs(parseFloat(ring.width) - head.width) > 0.5 || Math.abs(parseFloat(ring.height) - head.height) > 0.5) problems.push(`its ring round ${ring.width} by ${ring.height}, its head ${head.width} by ${head.height}`)
  return problems
}

// Runs in the page, on a card's state, the card found by its slot or by
// the element given: what is not drawn as A's card is.
function cardLook(state, theme, element = '[data-slot=card]') {
  const kit = window.kit
  const problems = []
  const card = state.querySelector(element)
  const style = getComputedStyle(card)
  const subtle = kit.token('border-subtle')
  const sides = ['Top', 'Right', 'Bottom', 'Left'].every((side) => style[`border${side}Width`] === '1px' && style[`border${side}Style`] === 'solid' && style[`border${side}Color`] === subtle)
  if (style.backgroundColor !== kit.token('card')) problems.push(`its surface ${style.backgroundColor}`)
  if (!sides) problems.push(`its edge ${style.borderWidth} ${style.borderStyle} ${style.borderColor}`)
  const corners = [style.borderTopLeftRadius, style.borderTopRightRadius, style.borderBottomRightRadius, style.borderBottomLeftRadius]
  if (corners.some((corner) => corner !== theme.cardCorner)) problems.push(`its corners ${corners.join(' ')}`)
  // A group is padded 20 by 16 on a phone, 24 at its sides from md on, and
  // 24 above and below from md on with a fine pointer alone, so that a
  // phone on its side keeps its height; and every group but the last is
  // closed by a hairline.
  const side = window.matchMedia('(min-width: 48rem)').matches ? '24px' : '16px'
  const end = window.matchMedia('(min-width: 48rem) and (pointer: fine)').matches ? '24px' : '20px'
  const padding = `${end} ${side} ${end} ${side}`
  const groups = [...card.querySelectorAll(':scope > [data-slot=card-content]')]
  groups.forEach((group, at) => {
    const each = getComputedStyle(group)
    const padded = `${each.paddingTop} ${each.paddingRight} ${each.paddingBottom} ${each.paddingLeft}`
    if (padded !== padding) problems.push(`group ${at + 1} padded ${padded}`)
    const closed = each.borderBottomWidth === '1px' && each.borderBottomStyle === 'solid' && each.borderBottomColor === subtle
    if (at < groups.length - 1 ? !closed : each.borderBottomWidth !== '0px') problems.push(`group ${at + 1} closed by ${each.borderBottomWidth} ${each.borderBottomStyle} ${each.borderBottomColor}`)
  })
  for (const header of card.querySelectorAll('[data-slot=card-header]')) {
    const title = getComputedStyle(header.querySelector('[data-slot=card-title]'))
    if (title.fontSize !== theme.base || title.fontWeight !== '600' || title.color !== kit.token('card-foreground')) problems.push(`a title ${title.fontSize} ${title.fontWeight} in ${title.color}`)
    const line = header.querySelector('[data-slot=card-description]')
    if (!line) continue
    const said = getComputedStyle(line)
    if (said.fontSize !== theme.line || said.color !== kit.token('muted-foreground')) problems.push(`a title's line ${said.fontSize} in ${said.color}`)
    if (getComputedStyle(header).rowGap !== '4px') problems.push(`a title and its line ${getComputedStyle(header).rowGap} apart`)
  }
  return problems
}

// Runs in the page, on the state of a card's sections: each group that is
// not a section named by its title, an h3, and each line not a paragraph.
function sectionsSay(state) {
  const problems = []
  for (const group of state.querySelectorAll('[data-slot=card-content]')) {
    const title = document.getElementById(group.getAttribute('aria-labelledby') ?? '')
    if (group.tagName !== 'SECTION' || !title || !group.contains(title) || title.tagName !== 'H3' || title.dataset.slot !== 'card-title') problems.push(`a group ${group.tagName} named by ${title?.tagName ?? 'nothing'}`)
  }
  for (const line of state.querySelectorAll('[data-slot=card-description]')) if (line.tagName !== 'P') problems.push(`a line ${line.tagName}`)
  return problems
}

// Runs in the page, on a badge's state: what is not drawn as A's badge is.
function badgeLook(state, meant) {
  const kit = window.kit
  const problems = []
  const badge = state.querySelector('[data-slot=badge]')
  const style = getComputedStyle(badge)
  const box = badge.getBoundingClientRect()
  const icon = badge.querySelector('svg').getBoundingClientRect()
  const side = parseFloat(meant.theme.icon)
  if (Math.abs(box.height - 20) > 0.5) problems.push(`${box.height} tall`)
  if (parseFloat(style.borderTopLeftRadius) < box.height / 2) problems.push(`its corner ${style.borderTopLeftRadius}`)
  if (style.backgroundColor !== kit.token(meant.fill)) problems.push(`its fill ${style.backgroundColor}, not ${kit.token(meant.fill)}`)
  if (style.color !== kit.token(meant.words)) problems.push(`its words ${style.color}, not ${kit.token(meant.words)}`)
  if (style.fontSize !== meant.theme.small || style.fontWeight !== '600') problems.push(`its words ${style.fontSize} of weight ${style.fontWeight}`)
  if (Math.abs(icon.width - side) > 0.5 || Math.abs(icon.height - side) > 0.5) problems.push(`its icon ${icon.width} by ${icon.height}`)
  return problems
}

// Runs in the page, on an alert or what holds one, for the kit's page and
// the App's screens alike: what is not drawn as A's band of that role,
// fill, edge (none where null) and icon is; its words in the text's colour
// and the small size, its corner, its room, and its icon's size by the
// theme, at A's stroke.
export function alertLook(root, meant) {
  const { colour, themed } = window.e2e
  const problems = []
  // Edged on all four sides by one width, style and colour.
  const edged = (style, width, tone) => ['Top', 'Right', 'Bottom', 'Left'].every((side) => style[`border${side}Width`] === width && style[`border${side}Style`] === 'solid' && style[`border${side}Color`] === tone)
  const band = root.matches('[data-slot=alert]') ? root : root.querySelector('[data-slot=alert]')
  const style = getComputedStyle(band)
  const icon = band.querySelector(':scope > svg')
  const iconBox = icon.getBoundingClientRect()
  const side = parseFloat(themed('width', '--spacing-icon-sm'))
  const corner = themed('border-top-left-radius', '--radius-md')
  const words = band.querySelector('[data-slot=alert-description]')
  if (band.getAttribute('role') !== meant.role) problems.push(`its role ${band.getAttribute('role')}`)
  if (style.backgroundColor !== colour(meant.fill)) problems.push(`its fill ${style.backgroundColor}, not ${colour(meant.fill)}`)
  if (!edged(style, '1px', meant.edge ? colour(meant.edge) : 'rgba(0, 0, 0, 0)')) problems.push(`its edge ${style.borderWidth} ${style.borderStyle} ${style.borderColor}`)
  const corners = [style.borderTopLeftRadius, style.borderTopRightRadius, style.borderBottomRightRadius, style.borderBottomLeftRadius]
  if (corners.some((each) => each !== corner)) problems.push(`its corners ${corners.join(' ')}`)
  const padded = `${style.paddingTop} ${style.paddingRight} ${style.paddingBottom} ${style.paddingLeft}`
  if (padded !== '8px 8px 8px 14px') problems.push(`padded ${padded}`)
  if (Math.abs(iconBox.width - side) > 0.5 || Math.abs(iconBox.height - side) > 0.5) problems.push(`its icon ${iconBox.width} by ${iconBox.height}`)
  if (getComputedStyle(icon).color !== colour(meant.icon)) problems.push(`its icon ${getComputedStyle(icon).color}, not ${colour(meant.icon)}`)
  if (getComputedStyle(icon).strokeWidth !== '1.75px') problems.push(`its icon's stroke ${getComputedStyle(icon).strokeWidth}`)
  if (getComputedStyle(words).color !== colour('foreground')) problems.push(`its words ${getComputedStyle(words).color}`)
  if (getComputedStyle(words).fontSize !== themed('font-size', '--text-sm')) problems.push(`its words of ${getComputedStyle(words).fontSize}`)
  if (style.minHeight !== themed('min-height', '--spacing-target')) problems.push(`its least height ${style.minHeight}`)
  return problems
}

// Runs in the page, on an item's state: what is not drawn as A's list of
// rows is.
function itemLook(state, meant) {
  const kit = window.kit
  const problems = []
  const group = state.querySelector('[data-slot=item-group]')
  if (group.getAttribute('role') !== 'list') problems.push(`the group's role ${group.getAttribute('role')}`)
  // Every row but the last is closed by a hairline, and every row but the
  // first has a top of 12.
  const rows = [...group.children]
  rows.forEach((row, at) => {
    const style = getComputedStyle(row)
    if (row.localName !== 'li' || row.dataset.slot !== 'item') problems.push(`row ${at + 1} a ${row.localName}`)
    if (style.fontSize !== getComputedStyle(group).fontSize) problems.push(`row ${at + 1} words of ${style.fontSize} of its own`)
    if (style.paddingTop !== (at === 0 ? '0px' : '12px')) problems.push(`row ${at + 1}'s top ${style.paddingTop}`)
    const closed = style.borderBottomWidth === '1px' && style.borderBottomStyle === 'solid' && style.borderBottomColor === kit.token('border-subtle')
    if (at < rows.length - 1 ? !closed : style.borderBottomWidth !== '0px') problems.push(`row ${at + 1} closed by ${style.borderBottomWidth} ${style.borderBottomStyle} ${style.borderBottomColor}`)

    // Its actions at its end, level with its top, or, beside plain words,
    // with their middle.
    const actions = row.querySelector('[data-slot=item-actions]')
    const what = row.querySelector(meant.words ? '[data-slot=item-text]' : '[data-slot=item-content]')
    if (actions) {
      const [box, beside, own] = [actions.getBoundingClientRect(), what.getBoundingClientRect(), row.getBoundingClientRect()]
      if (Math.abs(box.right - own.right) > 0.5) problems.push(`row ${at + 1}'s actions end at ${box.right}, the row at ${own.right}`)
      const level = meant.words ? (box.top + box.bottom) / 2 - (beside.top + beside.bottom) / 2 : box.top - beside.top
      if (Math.abs(level) > 0.5) problems.push(`row ${at + 1}'s actions ${level.toFixed(2)} off level with ${meant.words ? 'its words\' middle' : 'its top'}`)
    }
    if (meant.words) {
      const words = getComputedStyle(what)
      if (style.alignItems !== 'center') problems.push(`row ${at + 1} aligned ${style.alignItems}`)
      if (words.fontSize !== meant.theme.line || words.lineHeight !== meant.theme.lineHeight || words.color !== kit.token('foreground') || words.overflowWrap !== 'anywhere') {
        problems.push(`row ${at + 1}'s words ${words.fontSize}/${words.lineHeight} in ${words.color}, wrapping ${words.overflowWrap}`)
      }
    }
  })
  for (const title of group.querySelectorAll('[data-slot=item-title]')) {
    const style = getComputedStyle(title)
    if (style.fontSize !== meant.theme.base || style.lineHeight !== '20px' || style.fontWeight !== '600') problems.push(`a title ${style.fontSize}/${style.lineHeight} ${style.fontWeight}`)
  }
  for (const line of group.querySelectorAll('[data-slot=item-description]')) {
    const style = getComputedStyle(line)
    if (style.fontSize !== meant.theme.line || style.color !== kit.token('muted-foreground')) problems.push(`a line ${style.fontSize} in ${style.color}`)
  }
  return problems
}

// Runs in the page, on the state of rows that are links: what is not drawn
// as a row's own link is.
function rowLinkLook(state) {
  const kit = window.kit
  const problems = []
  const rows = [...state.querySelectorAll('[data-slot=item]')]
  for (const [at, row] of rows.entries()) {
    const link = row.querySelector(':scope > [data-slot=item-link]')
    const actions = row.querySelector(':scope > [data-slot=item-actions]')
    const meant = at === rows.length - 1 ? 'div' : 'a'
    if (link?.localName !== meant) {
      problems.push(`row ${at + 1} is ${link?.localName}, where it is ${meant}`)
      continue
    }
    const [box, own, beside] = [link.getBoundingClientRect(), row.getBoundingClientRect(), actions.getBoundingClientRect()]
    const style = getComputedStyle(link)
    if (Math.abs(box.left - own.left) > 0.5) problems.push(`row ${at + 1}'s link starts ${box.left - own.left} in`)
    const gap = parseFloat(getComputedStyle(row).columnGap)
    if (Math.abs(beside.left - gap - box.right) > 0.5) problems.push(`row ${at + 1}'s link ends ${beside.left - box.right} before its action, its row's gap ${gap}`)
    // The row's height, less the hairline that closes it.
    const inside = own.bottom - parseFloat(getComputedStyle(row).borderBottomWidth)
    if (Math.abs(box.top - own.top) > 0.5 || Math.abs(box.bottom - inside) > 0.5) problems.push(`row ${at + 1}'s link ${box.top}–${box.bottom} of the row's ${own.top}–${inside}`)
    if (box.height < 44 - 0.5) problems.push(`row ${at + 1}'s link ${box.height} tall`)
    if (style.color !== kit.token('foreground')) problems.push(`row ${at + 1}'s words in ${style.color}`)
    if (style.textDecorationLine !== 'none') problems.push(`row ${at + 1}'s words ${style.textDecorationLine}`)
    const card = getComputedStyle(state.querySelector('[data-slot=card]')).borderTopLeftRadius
    if (style.borderTopLeftRadius !== card) problems.push(`row ${at + 1}'s corner ${style.borderTopLeftRadius}, the card's ${card}`)
  }
  return problems
}

// Runs in the page, on a link in an item's line: its colour, whether it is
// underlined, the height of its box and of the line it stands in.
function linkLook(link) {
  const style = getComputedStyle(link)
  return {
    colour: style.color,
    underlined: style.textDecorationLine === 'underline',
    box: link.getBoundingClientRect().height,
    line: parseFloat(getComputedStyle(link.parentElement).lineHeight),
  }
}

// Runs in the page, on a portrait's state: what is not drawn as A's
// portrait of that width is, with the photo or without.
function portraitLook(state, meant) {
  const kit = window.kit
  const problems = []
  const portrait = state.querySelector('[data-testid=agent-portrait]')
  const box = portrait.getBoundingClientRect()
  const style = getComputedStyle(portrait)
  if (Math.abs(box.width - meant.width) > 0.5 || Math.abs(box.height - meant.width) > 0.5) problems.push(`${box.width} by ${box.height}`)
  if (style.borderTopLeftRadius !== '50%') problems.push(`its corner ${style.borderTopLeftRadius}`)
  if (style.overflowX !== 'hidden' || style.overflowY !== 'hidden') problems.push(`its overflow ${style.overflowX} ${style.overflowY}`)
  const after = getComputedStyle(portrait, '::after')
  if (!window.e2e.hairline(portrait) || after.position !== 'absolute' || after.inset !== '0px' || after.borderTopLeftRadius !== '50%') {
    problems.push(`its hairline ${after.boxShadow}, placed ${after.position} at ${after.inset}, its corner ${after.borderTopLeftRadius}`)
  }

  const photo = portrait.querySelector('[data-testid=portrait-photo]')
  if (meant.photo) {
    const drawnAt = photo?.getBoundingClientRect()
    if (!photo || !photo.complete || !photo.naturalWidth) problems.push(`no photo drawn (${photo ? `${photo.complete}, ${photo.naturalWidth}` : 'none'})`)
    else if (Math.abs(drawnAt.width - box.width) > 0.5 || Math.abs(drawnAt.height - box.height) > 0.5 || getComputedStyle(photo).objectFit !== 'cover') problems.push(`the photo ${drawnAt.width} by ${drawnAt.height}, ${getComputedStyle(photo).objectFit}`)
  } else {
    if (photo) problems.push('a photo, where none is given')
    const niche = getComputedStyle(portrait.querySelector('[data-testid=portrait-fallback]')).backgroundImage
    if (!niche.includes(kit.token('niche-top')) || !niche.includes(kit.token('niche-bottom'))) problems.push(`its niche ${niche}`)
    const letter = getComputedStyle(portrait.querySelector('[data-testid=portrait-initial]'))
    if (letter.color !== kit.token('niche-foreground')) problems.push(`its initial in ${letter.color}`)
    if (Math.abs(parseFloat(letter.fontSize) - 0.42 * box.width) > 0.5) problems.push(`its initial ${letter.fontSize} in a circle ${box.width} wide`)
  }
  return problems
}

// Runs in the page, on a seal's state: what is not drawn as A's seal there.
function sealLook(state, meant) {
  const kit = window.kit
  const { themed } = window.e2e
  const problems = []
  const seal = state.querySelector('[data-testid=app-seal]')
  const box = seal.getBoundingClientRect()
  const mark = seal.querySelector('svg').getBoundingClientRect()
  const style = getComputedStyle(seal)
  if (style.color !== kit.token(meant.ink)) problems.push(`its ink ${style.color}`)
  if (meant.tile) {
    const icon = parseFloat(themed('width', '--spacing-icon'))
    if (box.width !== 40 || box.height !== 40) problems.push(`its tile ${box.width} by ${box.height}`)
    if (`${style.borderTopWidth} ${style.borderTopStyle} ${style.borderTopColor}` !== `1px solid ${kit.token('app-edge')}`) problems.push(`its edge ${style.borderTopWidth} ${style.borderTopStyle} ${style.borderTopColor}`)
    if (style.borderTopLeftRadius !== themed('border-top-left-radius', '--radius-md')) problems.push(`its corner ${style.borderTopLeftRadius}`)
    if (mark.width !== icon || Math.abs(mark.left + mark.width / 2 - (box.left + box.width / 2)) > 0.5 || Math.abs(mark.top + mark.height / 2 - (box.top + box.height / 2)) > 0.5) problems.push(`its mark ${mark.width} wide at ${mark.left}, ${mark.top}`)
    return problems
  }
  const small = parseFloat(themed('width', '--spacing-icon-sm'))
  if (box.width !== small || box.height !== small || mark.width !== small) problems.push(`${box.width} by ${box.height}, its mark ${mark.width}`)
  if (style.marginRight !== `${1.5 * parseFloat(themed('width', '--spacing'))}px`) problems.push(`its room before the words ${style.marginRight}`)
  const range = document.createRange()
  range.setStart(seal.nextSibling, 0)
  range.setEnd(seal.nextSibling, 1)
  if (Math.abs(box.bottom - range.getBoundingClientRect().bottom) > 1.5) problems.push(`its foot ${box.bottom} from its words' ${range.getBoundingClientRect().bottom}`)
  return problems
}

// Runs in the page, on a meter's state: what it says otherwise than meant.
// With a share, a meter of 0 to 100 at its value, saying its words, named
// by its label, or by its name with the label kept from screen readers,
// its words drawn and kept from them too, since they hear the meter; with
// none, no meter, its label drawn alone, and heard its label, or its name
// in the label's place, then its words.
function meterSays(state, { value, says, label, name: given }) {
  const problems = []
  const meter = state.querySelector('[role=meter]')
  const words = state.querySelector('[data-testid$=-says]')
  const labelled = state.querySelector('[data-testid$=-label]')
  const drawn = !window.e2e.unseen(words)
  if (window.e2e.unseen(labelled)) problems.push('its label not drawn')
  if (labelled.getAttribute('aria-hidden') !== (given ? 'true' : null)) problems.push(`its label hidden from screen readers ${labelled.getAttribute('aria-hidden')}`)
  if (words.textContent.trim() !== says) problems.push(`it says "${words.textContent.trim()}"`)
  if (value === null) {
    if (meter) problems.push('a meter, where there is no share')
    if (drawn || words.hasAttribute('aria-hidden')) problems.push(`its words drawn ${drawn}, hidden from screen readers ${words.getAttribute('aria-hidden')}`)
    const parts = [labelled, state.querySelector('[data-testid$=-name]'), words].filter((part) => part && !part.closest('[aria-hidden=true]'))
    const heard = parts.map((part) => part.textContent.trim()).join(', ')
    if (heard !== `${given ?? label}, ${says}`) problems.push(`heard as "${heard}"`)
    if (parts.slice(given ? 0 : 1).some((part) => !window.e2e.unseen(part))) problems.push('its name or its words drawn')
    return problems
  }
  const values = meter ? ['aria-valuemin', 'aria-valuemax', 'aria-valuenow', 'aria-valuetext'].map((name) => meter.getAttribute(name)) : null
  if (JSON.stringify(values) !== JSON.stringify(['0', '100', String(value), says])) problems.push(`its values ${JSON.stringify(values)}`)
  const name = given ? meter?.getAttribute('aria-label') : document.getElementById(meter?.getAttribute('aria-labelledby') ?? '')?.textContent.trim()
  if (name !== (given ?? label)) problems.push(`named by "${name}"`)
  if (!drawn || words.getAttribute('aria-hidden') !== 'true') problems.push(`its words drawn ${drawn}, hidden from screen readers ${words.getAttribute('aria-hidden')}`)
  return problems
}

// Runs in the page, on a ring's state: what is not drawn as the ring of
// that share is, 14 wide, starting at the top, its stroke 3.
function ringLook(state, meant) {
  const kit = window.kit
  const problems = []
  const svg = state.querySelector('svg')
  const box = svg.getBoundingClientRect()
  const [track, fill] = state.querySelectorAll('circle')
  if (Math.abs(box.width - 14) > 0.5 || Math.abs(box.height - 14) > 0.5) problems.push(`a ring ${box.width} by ${box.height}`)
  if (getComputedStyle(svg).rotate !== '-90deg') problems.push(`turned ${getComputedStyle(svg).rotate}, where it starts at the top at -90deg`)
  for (const circle of [track, fill].filter(Boolean)) if (getComputedStyle(circle).strokeWidth !== '3px') problems.push(`a stroke of ${getComputedStyle(circle).strokeWidth}`)
  if (getComputedStyle(track).stroke !== kit.token('meter-track')) problems.push(`its track ${getComputedStyle(track).stroke}`)
  const words = state.querySelector('[data-testid=meter-ring-label]').getBoundingClientRect()
  if (Math.abs(words.left - box.right - parseFloat(meant.theme.gap)) > 0.5) problems.push(`its words ${words.left - box.right} from it`)
  if (!meant.filled && fill) problems.push('a fill, where none is drawn')
  if (meant.filled) {
    const colour = kit.token(meant.warn ? 'warning' : 'meter')
    const style = fill ? getComputedStyle(fill) : null
    if (!style || parseFloat(style.strokeDasharray) !== meant.filled || style.stroke !== colour) problems.push(`its fill ${style ? `${style.strokeDasharray} in ${style.stroke}` : 'none'}, not ${meant.filled} in ${colour}`)
  }
  return problems
}

// Runs in the page, on a progress's state: what is not drawn as A's
// progress is, a ring of the spinner's size and stroke, starting at the
// top, its track the meter's and its fill the meter's colour to its
// value, or none at none; and what it does not say of itself, as a
// progress bar of 0 to 100 at its value.
function progressLook(state, meant) {
  const kit = window.kit
  const problems = []
  const bar = state.querySelector('[role=progressbar]')
  const values = bar ? ['aria-valuemin', 'aria-valuemax', 'aria-valuenow'].map((name) => bar.getAttribute(name)) : null
  if (JSON.stringify(values) !== JSON.stringify(['0', '100', String(meant.value)])) problems.push(`its values ${JSON.stringify(values)}`)
  const svg = state.querySelector('svg')
  const box = svg.getBoundingClientRect()
  if (Math.abs(box.width - 14) > 0.5 || Math.abs(box.height - 14) > 0.5) problems.push(`a ring ${box.width} by ${box.height}`)
  if (getComputedStyle(svg).rotate !== '-90deg') problems.push(`turned ${getComputedStyle(svg).rotate}, where it starts at the top at -90deg`)
  if (svg.getAttribute('aria-hidden') !== 'true') problems.push('its ring heard by a screen reader')
  const [track, fill] = svg.querySelectorAll('circle')
  for (const circle of [track, fill].filter(Boolean)) {
    const style = getComputedStyle(circle)
    if (style.strokeWidth !== '2.5px' || style.strokeLinecap !== 'round' || style.fill !== 'none') problems.push(`a stroke of ${style.strokeWidth}, ${style.strokeLinecap} ends, filled ${style.fill}`)
  }
  if (getComputedStyle(track).stroke !== kit.token('meter-track')) problems.push(`its track ${getComputedStyle(track).stroke}`)
  if (!meant.value && fill) problems.push('a fill, where none is drawn')
  if (meant.value) {
    const style = fill ? getComputedStyle(fill) : null
    if (!style || parseFloat(style.strokeDasharray) !== meant.value || style.stroke !== kit.token('meter')) problems.push(`its fill ${style ? `${style.strokeDasharray} in ${style.stroke}` : 'none'}`)
  }
  return problems
}

// Runs in the page, on a spinner's state: what is not drawn as A's spinner
// is, an arc of the meter's colour on its track, 14 wide, kept from a
// screen reader, and, before words, 4 from them and inside their line.
function spinnerLook(state, meant) {
  const kit = window.kit
  const problems = []
  const svg = state.querySelector('svg')
  // Its box as laid out, before its turn: its own size about the middle of
  // the box drawn, which a turn does not move.
  const drawn = svg.getBoundingClientRect()
  const [width, height] = [parseFloat(getComputedStyle(svg).width), parseFloat(getComputedStyle(svg).height)]
  const middle = { x: drawn.left + drawn.width / 2, y: drawn.top + drawn.height / 2 }
  const box = { left: middle.x - width / 2, right: middle.x + width / 2, top: middle.y - height / 2, bottom: middle.y + height / 2 }
  const [track, arc] = svg.querySelectorAll('circle')
  if (Math.abs(width - 14) > 0.5 || Math.abs(height - 14) > 0.5) problems.push(`a spinner ${width} by ${height}`)
  if (svg.getAttribute('aria-hidden') !== 'true' || svg.hasAttribute('role') || svg.hasAttribute('aria-label')) problems.push(`heard by a screen reader: aria-hidden ${svg.getAttribute('aria-hidden')}, role ${svg.getAttribute('role')}`)
  for (const circle of [track, arc]) {
    const style = getComputedStyle(circle)
    if (style.strokeWidth !== '2.5px' || style.strokeLinecap !== 'round' || style.fill !== 'none') problems.push(`a stroke of ${style.strokeWidth}, ${style.strokeLinecap} ends, filled ${style.fill}`)
  }
  if (getComputedStyle(track).stroke !== kit.token('meter-track')) problems.push(`its track ${getComputedStyle(track).stroke}`)
  if (getComputedStyle(arc).stroke !== kit.token('meter') || parseFloat(getComputedStyle(arc).strokeDasharray) !== 30) problems.push(`its arc ${getComputedStyle(arc).strokeDasharray} in ${getComputedStyle(arc).stroke}`)
  if (meant.words) {
    const range = document.createRange()
    range.selectNodeContents(svg.nextSibling)
    const words = range.getClientRects()[0]
    // The line of its words: their line height about their middle, never
    // the paragraph round them, which may have room of its own.
    const height = parseFloat(getComputedStyle(state).lineHeight)
    const line = { top: words.top + words.height / 2 - height / 2, bottom: words.top + words.height / 2 + height / 2 }
    if (Math.abs(words.left - box.right - parseFloat(meant.theme.gap)) > 0.5) problems.push(`its words ${words.left - box.right} from it`)
    if (box.top < line.top - 0.5 || box.bottom > line.bottom + 0.5) problems.push(`out of its words' line: ${box.top}–${box.bottom} in ${line.top}–${line.bottom}`)
  }
  return problems
}

// Runs in the page, on a spinner's state: whether it turns, by its
// animation and by its turn read twice, a frame and more apart.
async function spinnerTurns(state) {
  const svg = state.querySelector('svg')
  const style = getComputedStyle(svg)
  const problems = []
  if (style.animationName !== 'spin' || style.animationIterationCount !== 'infinite' || style.animationPlayState !== 'running') problems.push(`its animation ${style.animationName} ${style.animationIterationCount} ${style.animationPlayState}`)
  const first = getComputedStyle(svg).transform
  await new Promise((resolve) => setTimeout(resolve, 150))
  const second = getComputedStyle(svg).transform
  if (first === second) problems.push(`not turning: ${first}, then ${second}`)
  return problems
}

// Runs in the page, on a spinner's state: whether it stands still.
async function spinnerStill(state) {
  const svg = state.querySelector('svg')
  const first = getComputedStyle(svg).transform
  await new Promise((resolve) => setTimeout(resolve, 150))
  const second = getComputedStyle(svg).transform
  const name = getComputedStyle(svg).animationName
  return name === 'none' && first === second && (first === 'none' || first === 'matrix(1, 0, 0, 1, 0, 0)') ? [] : [`its animation ${name}, turned ${first}, then ${second}`]
}

// Runs in the page, on a meter bar or what holds one, for the kit's page
// and the App's screens alike: what is not drawn as the bar of that share
// is: its track 6 tall in the track's colour; its fill from the track's
// start, as wide as `filled` and in the meter's grey or, when it warns, in
// amber, and none where nothing is filled; its label in the base size,
// medium, in the text's colour; and its share's words on a line of 24,
// where it has a value.
export function barLook(root, meant) {
  const { colour } = window.e2e
  const problems = []
  const svg = root.querySelector('svg')
  const [track] = svg.querySelectorAll('rect')
  const fill = root.querySelector('[data-testid=meter-bar-fill]')
  const box = svg.getBoundingClientRect()
  if (Math.abs(box.height - 6) > 0.5) problems.push(`a bar ${box.height} tall`)
  if (getComputedStyle(track).fill !== colour('meter-track')) problems.push(`its track ${getComputedStyle(track).fill}`)
  if (!meant.filled && fill) problems.push('a fill, where none is drawn')
  if (meant.filled) {
    const drawn = fill?.getBoundingClientRect()
    const share = drawn ? (100 * drawn.width) / track.getBoundingClientRect().width : 0
    const tone = fill ? getComputedStyle(fill).fill : 'nothing'
    if (!fill || Math.abs(share - meant.filled) > 0.1 || Math.abs(drawn.left - box.left) > 0.5 || tone !== colour(meant.warn ? 'warning' : 'meter')) problems.push(`its fill ${share.toFixed(2)}% from ${drawn ? drawn.left - box.left : '-'} in ${tone}, not ${meant.filled}% from its start${meant.warn ? ' in amber' : ''}`)
  }
  const label = getComputedStyle(root.querySelector('[data-testid=meter-bar-label]'))
  if (label.fontSize !== getComputedStyle(document.documentElement).fontSize || label.fontWeight !== '500' || label.color !== colour('foreground')) problems.push(`its label ${label.fontSize} ${label.fontWeight} in ${label.color}`)
  const says = getComputedStyle(root.querySelector('[data-testid=meter-bar-says]'))
  if (meant.value !== null && says.lineHeight !== '24px') problems.push(`its words on a line of ${says.lineHeight}`)
  return problems
}

// Runs in the page, on the page's section: what is not drawn as A's marks
// are, each pill's fill, face, corner and size against the words round it.
function marksLook(section, theme) {
  const kit = window.kit
  const problems = []
  const edged = (style, width, colour) => ['Top', 'Right', 'Bottom', 'Left'].every((side) => style[`border${side}Width`] === width && style[`border${side}Style`] === 'solid' && colour(style[`border${side}Color`]))
  const share = (element) => parseFloat(getComputedStyle(element).fontSize) / parseFloat(getComputedStyle(element.parentElement).fontSize)
  const sized = (element, meant) => Math.abs(share(element) - meant) < 0.005
  const characters = section.querySelector('[data-testid=kit-marks-characters]')
  for (const kind of ['mark-hidden', 'mark-foreign', 'mark-newline']) {
    const pill = characters.querySelector(`[data-testid=${kind}]`)
    const style = getComputedStyle(pill)
    if (style.backgroundColor !== kit.token('mark') || style.color !== kit.token('mark-foreground') || style.fontFamily !== theme.mono || style.fontWeight !== '600' || style.borderTopLeftRadius !== theme.markCorner || !sized(pill, 0.75)) {
      problems.push(`${kind}: ${style.color} on ${style.backgroundColor}, ${style.fontFamily} ${style.fontWeight}, its corner ${style.borderTopLeftRadius}, at ${share(pill).toFixed(3)} of its words`)
    }
  }
  const words = section.querySelector('[data-testid=kit-marks-words]')
  const markElement = words.querySelector('[data-testid=theo-mark]')
  const mark = getComputedStyle(markElement)
  if (!edged(mark, '1px', (colour) => colour === kit.token('input')) || kit.parse(mark.backgroundColor).a !== 0 || mark.color !== kit.token('muted-foreground') || mark.fontStyle !== 'italic' || mark.fontFamily !== theme.sans || mark.borderTopLeftRadius !== theme.pillCorner || !sized(markElement, 0.8)) {
    problems.push(`theo-mark: edged ${mark.borderWidth} ${mark.borderColor}, on ${mark.backgroundColor}, ${mark.color} ${mark.fontStyle} ${mark.fontFamily}, its corner ${mark.borderTopLeftRadius}, at ${share(markElement).toFixed(3)} of its words`)
  }
  const subjectElement = words.querySelector('[data-testid=subject]')
  const subject = getComputedStyle(subjectElement)
  if (subject.backgroundColor !== kit.token('sunken') || !edged(subject, '1px', (colour) => colour === kit.token('border-subtle')) || subject.borderTopLeftRadius !== theme.markCorner || subject.fontFamily !== theme.mono || !sized(subjectElement, 0.9)) {
    problems.push(`subject: on ${subject.backgroundColor}, edged ${subject.borderWidth} ${subject.borderColor}, its corner ${subject.borderTopLeftRadius}, ${subject.fontFamily}, at ${share(subjectElement).toFixed(3)} of its words`)
  }
  const cut = getComputedStyle(section.querySelector('[data-testid=kit-marks-cut] [data-testid=log-said]'))
  if (cut.color !== kit.token('muted-foreground') || cut.fontStyle !== 'italic' || cut.fontFamily !== theme.sans) problems.push(`log-said: ${cut.color} ${cut.fontStyle} ${cut.fontFamily}`)
  return problems
}
