// The looks of the log, read in the page against the theme's tokens through
// window.e2e, for the drives that reach it. Each is passed to
// page.evaluate, and returns its readings: what it found beside what A
// gives, as [what, found, wanted], or a line of its own where something is
// amiss; want() turns them into the lines that differ from A's drawing,
// empty when nothing does. A pill's faces at rest, held and focused are
// messages-look.mjs's faceLook, and the checkbox's and the chip's are the
// kit's, in kit/filters.mjs.

// What differs from A's drawing, as lines: each line a look wrote itself,
// and each reading whose found is not what A gives.
export function want(readings) {
  return readings.flatMap((reading) => {
    if (typeof reading === 'string') return [reading]
    const [what, found, wanted] = reading
    return JSON.stringify(found) === JSON.stringify(wanted) ? [] : [`${what}: ${JSON.stringify(found)}, where A gives ${JSON.stringify(wanted)}`]
  })
}

// The log at rest, as A draws it: its title in the App's display face at
// the page title's size; the level a label of small medium words beside
// the system's select, its face the field's edge on the card at the
// target's height and its words at 16 or more; each day's heading in the
// small words, semibold, in the text's colour; each day's entries a card,
// the card's fill in a subtle edge at the card's corner, its rows split by
// that edge and with no fill of their own; and in each row's head, padded
// 12 and 16 at its start, the time and the part in the small grey words,
// the part semibold, a warning's or an error's badge in its fill and
// words, the sentence in the small words of the text's colour, and the
// chevron of the small icon's size in grey at A's stroke.
export function logLook() {
  const { colour, themed } = window.e2e
  const readings = []
  const edges = (style) => ['Top', 'Right', 'Bottom', 'Left'].map((side) => `${style[`border${side}Width`]} ${style[`border${side}Style`]} ${style[`border${side}Color`]}`)
  const room = parseFloat(themed('width', '--spacing'))
  const large = window.innerWidth >= 768 && matchMedia('(pointer: fine)').matches

  const title = getComputedStyle(document.querySelector('#log-title'))
  readings.push(['the title', [title.fontFamily, title.fontSize, title.fontWeight], [themed('font-family', '--font-heading'), themed('font-size', large ? '--text-3xl' : '--text-2xl'), '600']])

  const label = document.querySelector('[data-testid=log-filters] label')
  if (label) {
    const style = getComputedStyle(label)
    readings.push(['the level\'s label', [style.fontSize, style.fontWeight, style.color], [themed('font-size', '--text-label'), '500', colour('foreground')]])
    const select = getComputedStyle(document.querySelector('#log-level'))
    readings.push(['the level\'s select', { edges: edges(select), fill: select.backgroundColor, corner: select.borderTopLeftRadius, height: select.height }, {
      edges: Array(4).fill(`1px solid ${colour('input')}`),
      fill: colour('card'),
      corner: themed('border-top-left-radius', '--radius-field'),
      height: themed('height', '--spacing-target'),
    }])
    if (parseFloat(select.fontSize) < 16) readings.push(`the level's select in words of ${select.fontSize}`)
    const field = label.parentElement.getBoundingClientRect()
    const box = document.querySelector('#log-level').getBoundingClientRect()
    if (Math.abs(label.getBoundingClientRect().top + label.getBoundingClientRect().height / 2 - (box.top + box.height / 2)) > 1 || box.left < label.getBoundingClientRect().right) readings.push('the level\'s label is not beside its select, level with it')
    if (Math.abs(field.top - document.querySelector('[data-testid=log-parts-button]').getBoundingClientRect().top) > 1) readings.push('the level and Components are not on one row')
  }

  for (const heading of document.querySelectorAll('[data-testid=log-day-title]')) {
    const style = getComputedStyle(heading)
    readings.push([`the day "${heading.textContent.trim()}"`, [style.fontSize, style.fontWeight, style.color], [themed('font-size', '--text-xs'), '600', colour('foreground')]])
  }

  for (const list of document.querySelectorAll('[data-testid=log-entries]')) {
    const card = getComputedStyle(list.parentElement)
    readings.push(['a day\'s card', { edges: edges(card), fill: card.backgroundColor, corner: card.borderTopLeftRadius }, {
      edges: Array(4).fill(`1px solid ${colour('border-subtle')}`),
      fill: colour('card'),
      corner: themed('border-top-left-radius', '--radius-card'),
    }])
  }

  const rows = [...document.querySelectorAll('[data-testid=log-entry-row]')].slice(0, 12)
  if (!rows.length) readings.push('no row')
  rows.forEach((row, index) => {
    const style = getComputedStyle(row)
    if (style.backgroundColor !== 'rgba(0, 0, 0, 0)') readings.push(`row ${index + 1} filled ${style.backgroundColor}`)
    const last = index === rows.length - 1 && !row.nextElementSibling
    readings.push([`row ${index + 1}'s edge under it`, `${style.borderBottomWidth} ${style.borderBottomStyle} ${style.borderBottomColor}`, last ? `0px solid ${colour('border')}` : `1px solid ${colour('border-subtle')}`])
    const head = getComputedStyle(row.querySelector('[data-testid=entry-head]'))
    readings.push([`row ${index + 1}'s head, its padding`, [head.paddingTop, head.paddingRight, head.paddingBottom, head.paddingLeft], [3, 3, 3, 4].map((steps) => `${steps * room}px`)])
    if (head.backgroundColor !== 'rgba(0, 0, 0, 0)') readings.push(`row ${index + 1}'s head filled ${head.backgroundColor}`)
    const meta = getComputedStyle(row.querySelector('[data-testid=entry-meta]'))
    readings.push([`row ${index + 1}'s time and part`, [meta.fontSize, meta.color], [themed('font-size', '--text-xs'), colour('muted-foreground')]])
    readings.push([`row ${index + 1}'s part`, getComputedStyle(row.querySelector('[data-testid=entry-part]')).fontWeight, '600'])
    const says = getComputedStyle(row.querySelector('[data-testid=entry-says]'))
    readings.push([`row ${index + 1}'s sentence`, [says.fontSize, says.color], [themed('font-size', '--text-sm'), colour('foreground')]])
    const badge = row.querySelector('[data-testid=entry-level][data-slot=badge]')
    if (badge) {
      const tone = badge.textContent.trim() === 'Error' ? 'destructive' : 'warning'
      const look = getComputedStyle(badge)
      readings.push([`row ${index + 1}'s badge`, [look.backgroundColor, look.color, look.fontSize, look.fontWeight, look.borderTopLeftRadius], [colour(`${tone}-subtle`), colour(tone), themed('font-size', '--text-xs'), '600', themed('border-top-left-radius', '--radius-full')]])
    }
    const chevron = row.querySelector('[data-testid=entry-head] > svg')
    const drawn = chevron.getBoundingClientRect()
    const small = parseFloat(themed('width', '--spacing-icon-sm'))
    readings.push([`row ${index + 1}'s chevron`, [drawn.width, drawn.height, getComputedStyle(chevron).color, getComputedStyle(chevron).strokeWidth], [small, small, colour('muted-foreground'), '1.75px']])
  })
  return readings
}

// An entry opened, as A draws it: its chevron turned up, and under its
// head its fields in a sunken well at the well's corner with no edge,
// padded 12 and set in from the row by 16 at its start and 12 at its end
// and under it; each field's name in grey and its value in monospace.
export function openedLook() {
  const { colour, themed } = window.e2e
  const readings = []
  const row = document.querySelector('[data-testid=log-entry-row]:has([aria-expanded=true])')
  if (!row) return ['no row open']
  const room = parseFloat(themed('width', '--spacing'))
  const turned = getComputedStyle(row.querySelector('[data-testid=entry-head] > svg'))
  if (turned.rotate !== '180deg' && !/^matrix\(-1, ?[^,]+, ?[^,]+, ?-1/.test(turned.transform)) readings.push(`its chevron not turned up: ${turned.rotate} ${turned.transform}`)
  const fields = row.querySelector('[data-testid=entry-fields]')
  const well = getComputedStyle(fields)
  readings.push(['its well', { fill: well.backgroundColor, corner: well.borderTopLeftRadius, edge: well.borderTopWidth, padding: [well.paddingTop, well.paddingRight, well.paddingBottom, well.paddingLeft] }, {
    fill: colour('sunken'),
    corner: themed('border-top-left-radius', '--radius-well'),
    edge: '0px',
    padding: Array(4).fill(`${3 * room}px`),
  }])
  const head = row.querySelector('[data-testid=entry-head]').getBoundingClientRect()
  const box = fields.getBoundingClientRect()
  const line = row.getBoundingClientRect()
  readings.push(['its well\'s place', [box.top - head.bottom, box.left - line.left, line.right - box.right, line.bottom - box.bottom - parseFloat(getComputedStyle(row).borderBottomWidth)], [0, 4 * room, 3 * room, 3 * room]])
  const name = getComputedStyle(fields.querySelector('dt'))
  readings.push(['a field\'s name', [name.color, name.fontSize], [colour('muted-foreground'), themed('font-size', '--text-sm')]])
  const value = getComputedStyle(fields.querySelector('dd'))
  readings.push(['a field\'s value', value.fontFamily, themed('font-family', '--font-mono')])
  return readings
}

// The ring round a row's head with the keyboard's focus: the theme's, drawn
// inside the head, whole inside the day's card.
export function headRingLook() {
  const { colour } = window.e2e
  const head = document.activeElement
  if (!head?.matches('[data-testid=entry-head]')) return ['no head has the focus']
  const style = getComputedStyle(head)
  const readings = []
  if (`${style.outlineWidth} ${style.outlineStyle} ${style.outlineColor}` !== `3px solid ${colour('ring')}`) readings.push(`its ring ${style.outlineWidth} ${style.outlineStyle} ${style.outlineColor}`)
  if (parseFloat(style.outlineOffset) > -parseFloat(style.outlineWidth)) readings.push(`its ring reaches past the head, at an offset of ${style.outlineOffset}`)
  const card = head.closest('[data-testid=log-entries]').parentElement.getBoundingClientRect()
  const box = head.getBoundingClientRect()
  if (box.left < card.left || box.right > card.right || box.top < card.top || box.bottom > card.bottom) readings.push('the head runs out of its card')
  return readings
}

// The filter of the parts, open, as A draws it: a card of the card's fill
// in its subtle edge at its corner, padded 16, its legend semibold in the
// body's words, and its rows each a target's height.
export function partsLook() {
  const { colour, themed } = window.e2e
  const readings = []
  const parts = document.querySelector('#log-parts')
  if (!parts) return ['the filter is not open']
  const card = getComputedStyle(parts)
  const room = parseFloat(themed('width', '--spacing'))
  readings.push(['its card', { edge: `${card.borderTopWidth} ${card.borderTopStyle} ${card.borderTopColor}`, fill: card.backgroundColor, corner: card.borderTopLeftRadius, padding: card.paddingTop }, {
    edge: `1px solid ${colour('border-subtle')}`,
    fill: colour('card'),
    corner: themed('border-top-left-radius', '--radius-card'),
    padding: `${4 * room}px`,
  }])
  const legend = getComputedStyle(parts.querySelector('legend'))
  readings.push(['its legend', [legend.fontSize, legend.fontWeight], [themed('font-size', '--text-base'), '600']])
  const target = parseFloat(themed('height', '--spacing-target'))
  const short = [...parts.querySelectorAll('[data-testid=log-part]')].filter((row) => row.getBoundingClientRect().height < target - 0.5)
  if (short.length) readings.push(`${short.length} rows under the target's height`)
  return readings
}

// A band of the App's news, as the kit's Alert draws it in a tone: the
// tone's soft fill and no edge to be seen, at the medium corner; its icon
// of the small size in the tone; its words in the small words of the
// text's colour; and its role.
export function bandLook(selector, tone, role) {
  const { colour, themed } = window.e2e
  const band = document.querySelector(selector)
  if (!band) return [`no band at ${selector}`]
  const style = getComputedStyle(band)
  const icon = band.querySelector(':scope > svg')
  const words = getComputedStyle(band.querySelector('[data-slot=alert-description]'))
  const small = parseFloat(themed('width', '--spacing-icon-sm'))
  const found = {
    role: band.getAttribute('role'),
    fill: style.backgroundColor,
    edge: style.borderTopColor,
    corner: style.borderTopLeftRadius,
    icon: icon ? [icon.getBoundingClientRect().width, getComputedStyle(icon).color, getComputedStyle(icon).strokeWidth] : null,
    words: [words.color, words.fontSize],
  }
  const wanted = {
    role,
    fill: colour(`${tone}-subtle`),
    edge: 'rgba(0, 0, 0, 0)',
    corner: themed('border-top-left-radius', '--radius-md'),
    icon: [small, colour(tone), '1.75px'],
    words: [colour('foreground'), themed('font-size', '--text-sm')],
  }
  return [[selector, found, wanted]]
}

// The pill of newer entries, raised over the list by the card's
// elevation, in the middle of the list. Its green is faceLook's.
export function pillLook() {
  const { themed } = window.e2e
  const readings = []
  const pill = document.querySelector('[data-testid=log-pill]')
  if (!pill) return ['no pill']
  // The card's elevation, after the shadows of nothing Tailwind sets before
  // it for the rings it does not draw.
  const shadow = getComputedStyle(pill).boxShadow
  const wanted = themed('box-shadow', '--elevation-md')
  if (wanted === 'none' || !shadow.endsWith(wanted)) readings.push(`its shadow ${shadow}, where A gives ${wanted}`)
  const list = document.querySelector('[data-testid=log-list]').getBoundingClientRect()
  const box = pill.getBoundingClientRect()
  if (Math.abs(box.left - list.left - (list.right - box.right)) > 1) readings.push('it is not in the middle of the list')
  return readings
}
