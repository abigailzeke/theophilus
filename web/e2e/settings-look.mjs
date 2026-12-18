// The looks of Settings, read in the page against the theme's tokens
// through window.e2e, for the drives that reach Settings and for the kit's
// page, which holds its index. Each is passed to page.evaluate or $eval,
// and returns what differs from A's drawing as lines, empty when nothing
// does. A pill's face is read by e2e/messages-look.mjs's faceLook.

// The Settings index, under the element given, with the item of the id
// given as the current one: each item a ghost pill of the index's width,
// 44 tall at least, its words at its start, 16 in, in the base size; the current
// one marked, filled in the pale green, its words green and semibold; the
// others bare, their words in the text's colour.
export function indexLook(root, current) {
  const { colour, themed } = window.e2e
  const problems = []
  const nav = root.matches('nav') ? root : root.querySelector('nav')
  const width = nav.getBoundingClientRect().width
  const base = getComputedStyle(document.documentElement).fontSize
  for (const item of nav.querySelectorAll('button')) {
    const style = getComputedStyle(item)
    const box = item.getBoundingClientRect()
    const name = item.textContent.trim()
    const now = item.id === current
    if ((item.getAttribute('aria-current') === 'location') !== now) problems.push(`${name} ${now ? 'not marked' : 'marked'} current`)
    if (item.dataset.variant !== 'ghost') problems.push(`${name} of the variant ${item.dataset.variant}`)
    if (box.height < 44 || Math.abs(box.width - width) > 0.5) problems.push(`${name} ${box.width} by ${box.height} in an index ${width} wide`)
    const range = document.createRange()
    range.selectNodeContents(item)
    const start = range.getBoundingClientRect().left - box.left
    if (Math.abs(start - parseFloat(style.paddingLeft) - parseFloat(style.borderLeftWidth)) > 0.5 || style.paddingLeft !== `${4 * parseFloat(themed('width', '--spacing'))}px` || style.fontSize !== base) problems.push(`${name}'s words ${start} from its start, padded ${style.paddingLeft}, at ${style.fontSize}`)
    const meant = now ? [colour('primary-subtle'), colour('primary-text'), '600'] : ['rgba(0, 0, 0, 0)', colour('foreground'), '500']
    const drawn = [style.backgroundColor, style.color, style.fontWeight]
    if (drawn.join() !== meant.join()) problems.push(`${name} filled ${drawn[0]}, its words ${drawn[1]} at ${drawn[2]}, where the theme gives ${meant.join(', ')}`)
    if (style.borderTopColor !== 'rgba(0, 0, 0, 0)') problems.push(`${name} edged ${style.borderTopColor}`)
  }
  return problems
}

// Settings as it stands, at rest:
// - its title, 2xl, 3xl on a wide screen with a fine pointer;
// - each section's heading, xl and semibold, its line in grey 4 under it,
//   and 40 between one section and the next;
// - each card, the surface edged all round by a hairline at A's corner, its
//   groups padded 20 by 16, 24 at the sides from md on and 24 above and
//   below with a fine pointer alone, and split by hairlines; Connections,
//   which draws its own groups, is read by its own drives;
// - the groups' headings in the base size, semibold;
// - Appearance's pill edged in the control's edge, the chosen segment in
//   her green with its words light, the others bare;
// - each model's select at rest: the card's fill in the control's edge, a
//   field's corner and height, its words 16 or more.
export function settingsLook() {
  const { colour, themed } = window.e2e
  const problems = []
  const want = (what, found, wanted) => {
    if (JSON.stringify(found) !== JSON.stringify(wanted)) problems.push(`${what}: ${JSON.stringify(found)}, where A gives ${JSON.stringify(wanted)}`)
  }
  const step = parseFloat(themed('width', '--spacing'))
  const px = (steps) => `${steps * step}px`
  const md = matchMedia('(min-width: 48rem)').matches
  const fine = matchMedia('(min-width: 48rem) and (pointer: fine)').matches
  const edge = (style, side = 'Top') => `${style[`border${side}Width`]} ${style[`border${side}Style`]} ${style[`border${side}Color`]}`
  const words = (element) => {
    const style = getComputedStyle(element)
    return [style.fontSize, style.fontWeight, style.color]
  }

  want('the title', words(document.getElementById('settings-title')), [themed('font-size', fine ? '--text-3xl' : '--text-2xl'), '600', colour('foreground')])

  const sections = [...document.querySelectorAll('[data-testid=settings-section]')]
  sections.forEach((section, at) => {
    want(`${section.id}'s heading`, words(section.querySelector('h2')), [themed('font-size', '--text-xl'), '600', colour('foreground')])
    const line = section.querySelector('[data-testid=settings-section-says]')
    want(`${section.id}'s line`, [...words(line), Math.round(line.getBoundingClientRect().top - section.querySelector('h2').getBoundingClientRect().bottom)], [themed('font-size', '--text-sm'), '400', colour('muted-foreground'), step])
    if (at) want(`the room above ${section.id}`, Math.round(section.getBoundingClientRect().top - sections[at - 1].getBoundingClientRect().bottom), 10 * step)
  })

  const hairline = `1px solid ${colour('border-subtle')}`
  for (const card of document.querySelectorAll('[data-testid=settings-panel] [data-slot=card]')) {
    const where = card.closest('section').id
    const style = getComputedStyle(card)
    want(`${where}'s card`, [style.backgroundColor, ...['Top', 'Right', 'Bottom', 'Left'].map((side) => edge(style, side)), style.borderTopLeftRadius], [colour('card'), hairline, hairline, hairline, hairline, themed('border-top-left-radius', '--radius-card')])
    // Settings' own groups: Connections draws its own, and holds them.
    const groups = [...card.children].filter((group) => !group.matches('[data-testid=connections-group]'))
    groups.forEach((group, at) => {
      const each = getComputedStyle(group)
      const closed = group.nextElementSibling !== null
      want(`${where}'s group ${at + 1}, its room`, [each.paddingTop, each.paddingRight, each.paddingBottom, each.paddingLeft], [px(fine ? 6 : 5), px(md ? 6 : 4), px(fine ? 6 : 5), px(md ? 6 : 4)])
      want(`${where}'s group ${at + 1}, closed`, closed ? edge(each, 'Bottom') : each.borderBottomWidth, closed ? hairline : '0px')
    })
  }

  for (const heading of document.querySelectorAll('#settings-models, #settings-permissions, [data-testid=settings-permissions] h4')) {
    want(`the heading "${heading.textContent.trim()}"`, words(heading), [themed('font-size', '--text-base'), '600', colour('foreground')])
  }

  const pill = document.querySelector('[data-testid=appearance]')
  if (pill) {
    want("Appearance's pill", [edge(getComputedStyle(pill)), getComputedStyle(pill).backgroundColor], [`1px solid ${colour('input')}`, colour('card')])
    for (const segment of pill.querySelectorAll('[role=radio]')) {
      const style = getComputedStyle(segment)
      const chosen = segment.getAttribute('aria-checked') === 'true'
      const height = segment.getBoundingClientRect().height
      want(`the segment ${segment.textContent.trim()}, ${chosen ? 'chosen' : 'not chosen'}`, [style.backgroundColor, style.color, height >= 44], chosen ? [colour('primary'), colour('primary-foreground'), true] : ['rgba(0, 0, 0, 0)', colour('foreground'), true])
    }
  }

  for (const select of document.querySelectorAll('[data-testid=model-row] select')) {
    const style = getComputedStyle(select)
    want(`${select.id} at rest`, [style.backgroundColor, edge(style), style.borderTopLeftRadius, style.height, parseFloat(style.fontSize) >= 16], [colour('card'), `1px solid ${colour('input')}`, themed('border-top-left-radius', '--radius-field'), themed('height', '--spacing-field'), true])
  }
  return problems
}

// The shell's switch, by the state given: off, its track the muted fill
// in the control's edge and its thumb grey; on, its track her green in the
// green's edge and its thumb light; held, its track dashed and bare and its
// words grey; and focused by the keyboard, the theme's ring round the row.
// Its words are the base size, its state word grey.
export function switchLook(state) {
  const { colour } = window.e2e
  const problems = []
  const row = document.querySelector('[data-testid=every-shell-command]')
  const track = row.querySelector('[data-slot=switch-track]')
  const thumb = row.querySelector('[data-slot=switch-thumb]')
  const words = getComputedStyle(row.querySelector('[data-slot=switch-label]'))
  const said = getComputedStyle(row.querySelector('[data-slot=switch-state]'))
  const look = getComputedStyle(track)
  const found = {
    checked: row.getAttribute('aria-checked'),
    track: [look.backgroundColor, `${look.borderTopWidth} ${look.borderTopStyle} ${look.borderTopColor}`],
    thumb: getComputedStyle(thumb).backgroundColor,
    words: [words.fontSize, words.color],
    state: said.color,
    height: row.getBoundingClientRect().height >= 44,
  }
  const base = getComputedStyle(document.documentElement).fontSize
  const wanted = {
    off: { checked: 'false', track: [colour('muted'), `1px solid ${colour('input')}`], thumb: colour('muted-foreground'), words: [base, colour('foreground')], state: colour('muted-foreground'), height: true },
    on: { checked: 'true', track: [colour('primary'), `1px solid ${colour('primary-edge')}`], thumb: colour('primary-foreground'), words: [base, colour('foreground')], state: colour('muted-foreground'), height: true },
    held: { checked: 'false', track: ['rgba(0, 0, 0, 0)', `1px dashed ${colour('input')}`], thumb: colour('input'), words: [base, colour('muted-foreground')], state: colour('muted-foreground'), height: true },
  }
  if (state === 'focused') {
    const style = getComputedStyle(row)
    const ring = `${style.outlineWidth} ${style.outlineStyle} ${style.outlineColor}`
    if (document.activeElement !== row || ring !== `3px solid ${colour('ring')}`) problems.push(`the switch, focused: ${document.activeElement === row ? ring : 'not focused'}`)
    return problems
  }
  if (JSON.stringify(found) !== JSON.stringify(wanted[state])) problems.push(`the switch, ${state}: ${JSON.stringify(found)}, where A gives ${JSON.stringify(wanted[state])}`)
  return problems
}

// A meter bar, under the element given: its track in the meter's track
// colour, 6 tall and the bar's width; its fill from the left, as wide as
// the share given, in the meter's grey or, when it warns, in amber; none
// with no share; its label in the base size, medium, and its share in grey.
export function meterLook(bar, { filled, warn = false }) {
  const { colour } = window.e2e
  const problems = []
  const svg = bar.querySelector('svg')
  const track = svg.querySelector('rect')
  const fill = bar.querySelector('[data-testid=meter-bar-fill]')
  const box = svg.getBoundingClientRect()
  const where = bar.dataset.testid
  if (Math.abs(box.height - 6) > 0.5) problems.push(`${where}: a bar ${box.height} tall`)
  if (getComputedStyle(track).fill !== colour('meter-track')) problems.push(`${where}: its track ${getComputedStyle(track).fill}`)
  if (!filled && fill) problems.push(`${where}: a fill, where none is drawn`)
  if (filled) {
    const drawn = fill?.getBoundingClientRect()
    const share = drawn ? (100 * drawn.width) / box.width : 0
    const tone = fill ? getComputedStyle(fill).fill : 'nothing'
    if (!fill || Math.abs(share - filled) > 0.2 || Math.abs(drawn.left - box.left) > 0.5 || tone !== colour(warn ? 'warning' : 'meter')) problems.push(`${where}: its fill ${share.toFixed(2)}% from ${drawn ? drawn.left - box.left : '-'} in ${tone}, where A gives ${filled}% from the left in ${warn ? 'amber' : 'the meter\'s grey'}`)
  }
  const label = getComputedStyle(bar.querySelector('[data-testid=meter-bar-label]'))
  if (label.fontSize !== getComputedStyle(document.documentElement).fontSize || label.fontWeight !== '500' || label.color !== colour('foreground')) problems.push(`${where}: its label ${label.fontSize} ${label.fontWeight} in ${label.color}`)
  return problems
}

// A model's field, by its select's id and the state given: at rest, the
// select's face as settingsLook reads it; focused by the keyboard, the
// theme's ring round the select; in error, the App's sentence under the
// select, red with its icon in red at A's stroke, and the select's edge
// plain, since it shows what the server holds.
export function fieldLook(id, state) {
  const { colour } = window.e2e
  const problems = []
  const select = document.getElementById(id)
  const row = select.closest('[data-testid=model-row]')
  const style = getComputedStyle(select)
  if (state === 'focused') {
    const ring = `${style.outlineWidth} ${style.outlineStyle} ${style.outlineColor}`
    if (document.activeElement !== select || ring !== `3px solid ${colour('ring')}`) problems.push(`${id}, focused: ${document.activeElement === select ? ring : 'not focused'}`)
    return problems
  }
  const plain = `1px solid ${colour('input')}`
  if (`${style.borderTopWidth} ${style.borderTopStyle} ${style.borderTopColor}` !== plain || style.boxShadow !== 'none') problems.push(`${id}'s edge ${style.borderTopWidth} ${style.borderTopStyle} ${style.borderTopColor}, ${style.boxShadow}`)
  const error = row.querySelector('[data-slot=field-error]')
  if (state === 'rest') {
    if (error) problems.push(`${id}: a sentence in error at rest`)
    return problems
  }
  if (!error) return [...problems, `${id}: no sentence in error`]
  const icon = getComputedStyle(error.querySelector('svg'))
  const red = colour('destructive')
  const found = [getComputedStyle(error).color, getComputedStyle(error).fontWeight, icon.color, icon.strokeWidth, error.getBoundingClientRect().top >= select.getBoundingClientRect().bottom]
  if (JSON.stringify(found) !== JSON.stringify([red, '500', red, '1.75px', true])) problems.push(`${id}'s sentence in error: ${JSON.stringify(found)}`)
  return problems
}

// "Saved." under a model's select: medium, in the green of chosen marks,
// after its check, in the green too at A's stroke.
export function savedLook(id) {
  const { colour } = window.e2e
  const said = document.getElementById(id).closest('[data-testid=model-row]').querySelector('[data-testid=model-state]')
  if (!said) return [`${id}: nothing said`]
  const style = getComputedStyle(said)
  const icon = said.querySelector('svg')
  const found = [said.textContent.trim(), style.color, style.fontWeight, icon ? getComputedStyle(icon).color : null, icon ? getComputedStyle(icon).strokeWidth : null]
  const green = colour('primary-text')
  return JSON.stringify(found) === JSON.stringify(['Saved.', green, '500', green, '1.75px']) ? [] : [`${id}'s "Saved.": ${JSON.stringify(found)}`]
}
