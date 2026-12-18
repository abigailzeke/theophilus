// The looks of the log, read in the page against the theme's tokens through
// window.e2e, for the drives that reach it, and its checkbox's and chip's
// for the kit's page too. Each is passed to page.evaluate, and returns what
// differs from A's drawing as lines, empty when nothing does. A pill's
// faces at rest, held and focused are messages-look.mjs's faceLook.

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
  const problems = []
  const want = (what, found, wanted) => {
    if (JSON.stringify(found) !== JSON.stringify(wanted)) problems.push(`${what}: ${JSON.stringify(found)}, where A gives ${JSON.stringify(wanted)}`)
  }
  const edges = (style) => ['Top', 'Right', 'Bottom', 'Left'].map((side) => `${style[`border${side}Width`]} ${style[`border${side}Style`]} ${style[`border${side}Color`]}`)
  const room = parseFloat(themed('width', '--spacing'))
  const large = window.innerWidth >= 768 && matchMedia('(pointer: fine)').matches

  const title = getComputedStyle(document.querySelector('#log-title'))
  want('the title', [title.fontFamily, title.fontSize, title.fontWeight], [themed('font-family', '--font-heading'), themed('font-size', large ? '--text-3xl' : '--text-2xl'), '600'])

  const label = document.querySelector('[data-testid=log-filters] label')
  if (label) {
    const style = getComputedStyle(label)
    want('the level\'s label', [style.fontSize, style.fontWeight, style.color], [themed('font-size', '--text-label'), '500', colour('foreground')])
    const select = getComputedStyle(document.querySelector('#log-level'))
    want('the level\'s select', { edges: edges(select), fill: select.backgroundColor, corner: select.borderTopLeftRadius, height: select.height }, {
      edges: Array(4).fill(`1px solid ${colour('input')}`),
      fill: colour('card'),
      corner: themed('border-top-left-radius', '--radius-field'),
      height: themed('height', '--spacing-target'),
    })
    if (parseFloat(select.fontSize) < 16) problems.push(`the level's select in words of ${select.fontSize}`)
    const field = label.parentElement.getBoundingClientRect()
    const box = document.querySelector('#log-level').getBoundingClientRect()
    if (Math.abs(label.getBoundingClientRect().top + label.getBoundingClientRect().height / 2 - (box.top + box.height / 2)) > 1 || box.left < label.getBoundingClientRect().right) problems.push('the level\'s label is not beside its select, level with it')
    if (Math.abs(field.top - document.querySelector('[data-testid=log-parts-button]').getBoundingClientRect().top) > 1) problems.push('the level and Components are not on one row')
  }

  for (const heading of document.querySelectorAll('[data-testid=log-day-title]')) {
    const style = getComputedStyle(heading)
    want(`the day "${heading.textContent.trim()}"`, [style.fontSize, style.fontWeight, style.color], [themed('font-size', '--text-xs'), '600', colour('foreground')])
  }

  for (const list of document.querySelectorAll('[data-testid=log-entries]')) {
    const card = getComputedStyle(list.parentElement)
    want('a day\'s card', { edges: edges(card), fill: card.backgroundColor, corner: card.borderTopLeftRadius }, {
      edges: Array(4).fill(`1px solid ${colour('border-subtle')}`),
      fill: colour('card'),
      corner: themed('border-top-left-radius', '--radius-card'),
    })
  }

  const rows = [...document.querySelectorAll('[data-testid=log-entry-row]')].slice(0, 12)
  if (!rows.length) problems.push('no row')
  rows.forEach((row, index) => {
    const style = getComputedStyle(row)
    if (style.backgroundColor !== 'rgba(0, 0, 0, 0)') problems.push(`row ${index + 1} filled ${style.backgroundColor}`)
    const last = index === rows.length - 1 && !row.nextElementSibling
    want(`row ${index + 1}'s edge under it`, `${style.borderBottomWidth} ${style.borderBottomStyle} ${style.borderBottomColor}`, last ? `0px solid ${colour('border')}` : `1px solid ${colour('border-subtle')}`)
    const head = getComputedStyle(row.querySelector('[data-testid=entry-head]'))
    want(`row ${index + 1}'s head, its padding`, [head.paddingTop, head.paddingRight, head.paddingBottom, head.paddingLeft], [3, 3, 3, 4].map((steps) => `${steps * room}px`))
    if (head.backgroundColor !== 'rgba(0, 0, 0, 0)') problems.push(`row ${index + 1}'s head filled ${head.backgroundColor}`)
    const meta = getComputedStyle(row.querySelector('[data-testid=entry-meta]'))
    want(`row ${index + 1}'s time and part`, [meta.fontSize, meta.color], [themed('font-size', '--text-xs'), colour('muted-foreground')])
    want(`row ${index + 1}'s part`, getComputedStyle(row.querySelector('[data-testid=entry-part]')).fontWeight, '600')
    const says = getComputedStyle(row.querySelector('[data-testid=entry-says]'))
    want(`row ${index + 1}'s sentence`, [says.fontSize, says.color], [themed('font-size', '--text-sm'), colour('foreground')])
    const badge = row.querySelector('[data-testid=entry-level][data-slot=badge]')
    if (badge) {
      const tone = badge.textContent.trim() === 'Error' ? 'destructive' : 'warning'
      const look = getComputedStyle(badge)
      want(`row ${index + 1}'s badge`, [look.backgroundColor, look.color, look.fontSize, look.fontWeight, look.borderTopLeftRadius], [colour(`${tone}-subtle`), colour(tone), themed('font-size', '--text-xs'), '600', themed('border-top-left-radius', '--radius-full')])
    }
    const chevron = row.querySelector('[data-testid=entry-head] > svg')
    const drawn = chevron.getBoundingClientRect()
    const small = parseFloat(themed('width', '--spacing-icon-sm'))
    want(`row ${index + 1}'s chevron`, [drawn.width, drawn.height, getComputedStyle(chevron).color, getComputedStyle(chevron).strokeWidth], [small, small, colour('muted-foreground'), '1.75px'])
  })
  return problems
}

// An entry opened, as A draws it: its chevron turned up, and under its
// head its fields in a sunken well at the well's corner with no edge,
// padded 12 and set in from the row by 16 at its start and 12 at its end
// and under it; each field's name in grey and its value in monospace.
export function openedLook() {
  const { colour, themed } = window.e2e
  const problems = []
  const row = document.querySelector('[data-testid=log-entry-row]:has([aria-expanded=true])')
  if (!row) return ['no row open']
  const room = parseFloat(themed('width', '--spacing'))
  const want = (what, found, wanted) => {
    if (JSON.stringify(found) !== JSON.stringify(wanted)) problems.push(`${what}: ${JSON.stringify(found)}, where A gives ${JSON.stringify(wanted)}`)
  }
  const turned = getComputedStyle(row.querySelector('[data-testid=entry-head] > svg'))
  if (turned.rotate !== '180deg' && !/^matrix\(-1, ?[^,]+, ?[^,]+, ?-1/.test(turned.transform)) problems.push(`its chevron not turned up: ${turned.rotate} ${turned.transform}`)
  const fields = row.querySelector('[data-testid=entry-fields]')
  const well = getComputedStyle(fields)
  want('its well', { fill: well.backgroundColor, corner: well.borderTopLeftRadius, edge: well.borderTopWidth, padding: [well.paddingTop, well.paddingRight, well.paddingBottom, well.paddingLeft] }, {
    fill: colour('sunken'),
    corner: themed('border-top-left-radius', '--radius-well'),
    edge: '0px',
    padding: Array(4).fill(`${3 * room}px`),
  })
  const head = row.querySelector('[data-testid=entry-head]').getBoundingClientRect()
  const box = fields.getBoundingClientRect()
  const line = row.getBoundingClientRect()
  want('its well\'s place', [box.top - head.bottom, box.left - line.left, line.right - box.right, line.bottom - box.bottom - parseFloat(getComputedStyle(row).borderBottomWidth)], [0, 4 * room, 3 * room, 3 * room])
  const name = getComputedStyle(fields.querySelector('dt'))
  want('a field\'s name', [name.color, name.fontSize], [colour('muted-foreground'), themed('font-size', '--text-sm')])
  const value = getComputedStyle(fields.querySelector('dd'))
  want('a field\'s value', value.fontFamily, themed('font-family', '--font-mono'))
  return problems
}

// The ring round a row's head with the keyboard's focus: the theme's, drawn
// inside the head, whole inside the day's card.
export function headRingLook() {
  const { colour } = window.e2e
  const head = document.activeElement
  if (!head?.matches('[data-testid=entry-head]')) return ['no head has the focus']
  const style = getComputedStyle(head)
  const problems = []
  if (`${style.outlineWidth} ${style.outlineStyle} ${style.outlineColor}` !== `3px solid ${colour('ring')}`) problems.push(`its ring ${style.outlineWidth} ${style.outlineStyle} ${style.outlineColor}`)
  if (parseFloat(style.outlineOffset) > -parseFloat(style.outlineWidth)) problems.push(`its ring reaches past the head, at an offset of ${style.outlineOffset}`)
  const card = head.closest('[data-testid=log-entries]').parentElement.getBoundingClientRect()
  const box = head.getBoundingClientRect()
  if (box.left < card.left || box.right > card.right || box.top < card.top || box.bottom > card.bottom) problems.push('the head runs out of its card')
  return problems
}

// The filter of the parts, open, as A draws it: a card of the card's fill
// in its subtle edge at its corner, padded 16, its legend semibold in the
// body's words, and its rows each a target's height.
export function partsLook() {
  const { colour, themed } = window.e2e
  const problems = []
  const want = (what, found, wanted) => {
    if (JSON.stringify(found) !== JSON.stringify(wanted)) problems.push(`${what}: ${JSON.stringify(found)}, where A gives ${JSON.stringify(wanted)}`)
  }
  const parts = document.querySelector('#log-parts')
  if (!parts) return ['the filter is not open']
  const card = getComputedStyle(parts)
  const room = parseFloat(themed('width', '--spacing'))
  want('its card', { edge: `${card.borderTopWidth} ${card.borderTopStyle} ${card.borderTopColor}`, fill: card.backgroundColor, corner: card.borderTopLeftRadius, padding: card.paddingTop }, {
    edge: `1px solid ${colour('border-subtle')}`,
    fill: colour('card'),
    corner: themed('border-top-left-radius', '--radius-card'),
    padding: `${4 * room}px`,
  })
  const legend = getComputedStyle(parts.querySelector('legend'))
  want('its legend', [legend.fontSize, legend.fontWeight], [themed('font-size', '--text-base'), '600'])
  const target = parseFloat(themed('height', '--spacing-target'))
  const short = [...parts.querySelectorAll('[data-testid=log-part]')].filter((row) => row.getBoundingClientRect().height < target - 0.5)
  if (short.length) problems.push(`${short.length} rows under the target's height`)
  return problems
}

// A pill of her green, as the kit's default Button draws it: her green in
// its edge, its words the green's own, at the control's corner.
export function greenLook(selector) {
  const { colour, themed } = window.e2e
  const button = document.querySelector(selector)
  if (!button) return [`no button at ${selector}`]
  const style = getComputedStyle(button)
  const found = { fill: style.backgroundColor, edge: `${style.borderTopWidth} ${style.borderTopStyle} ${style.borderTopColor}`, words: style.color, corner: style.borderTopLeftRadius }
  const wanted = { fill: colour('primary'), edge: `1px solid ${colour('primary-edge')}`, words: colour('primary-foreground'), corner: themed('border-top-left-radius', '--radius-control') }
  return JSON.stringify(found) === JSON.stringify(wanted) ? [] : [`${selector}: ${JSON.stringify(found)}, where A gives ${JSON.stringify(wanted)}`]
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
  return JSON.stringify(found) === JSON.stringify(wanted) ? [] : [`${selector}: ${JSON.stringify(found)}, where A gives ${JSON.stringify(wanted)}`]
}

// The pill of newer entries, raised over the list by the card's
// elevation, in the middle of the list. Its green is greenLook's.
export function pillLook() {
  const { themed } = window.e2e
  const problems = []
  const pill = document.querySelector('[data-testid=log-pill]')
  if (!pill) return ['no pill']
  // The card's elevation, after the shadows of nothing Tailwind sets before
  // it for the rings it does not draw.
  const shadow = getComputedStyle(pill).boxShadow
  const wanted = themed('box-shadow', '--elevation-md')
  if (wanted === 'none' || !shadow.endsWith(wanted)) problems.push(`its shadow ${shadow}, where A gives ${wanted}`)
  const list = document.querySelector('[data-testid=log-list]').getBoundingClientRect()
  const box = pill.getBoundingClientRect()
  if (Math.abs(box.left - list.left - (list.right - box.right)) > 1) problems.push('it is not in the middle of the list')
  return problems
}

// Each chip, as A draws it: a pill of the control's edge on the card, at
// the control's corner, its words small and medium in the text's colour,
// as tall as its control's target and its two edges; its control a round
// target with no fill, its cross of the small icon's size, grey, at A's
// stroke.
export function chipLook(pill) {
  const { colour, themed } = window.e2e
  const problems = []
  const want = (what, found, wanted) => {
    if (JSON.stringify(found) !== JSON.stringify(wanted)) problems.push(`${what}: ${JSON.stringify(found)}, where A gives ${JSON.stringify(wanted)}`)
  }
  const style = getComputedStyle(pill)
  const target = parseFloat(themed('width', '--spacing-target'))
  const small = parseFloat(themed('width', '--spacing-icon-sm'))
  want('a chip', {
    edge: `${style.borderTopWidth} ${style.borderTopStyle} ${style.borderTopColor}`,
    fill: style.backgroundColor,
    corner: style.borderTopLeftRadius,
    words: [style.color, style.fontSize, style.fontWeight],
    height: pill.getBoundingClientRect().height,
  }, {
    edge: `1px solid ${colour('input')}`,
    fill: colour('card'),
    corner: themed('border-top-left-radius', '--radius-control'),
    words: [colour('foreground'), themed('font-size', '--text-sm'), '500'],
    height: target + 2,
  })
  const button = pill.querySelector('button')
  const face = button.getBoundingClientRect()
  const cross = button.querySelector('svg')
  want('a chip\'s control', {
    size: [face.width, face.height],
    corner: getComputedStyle(button).borderTopLeftRadius,
    fill: getComputedStyle(button).backgroundColor,
    cross: [cross.getBoundingClientRect().width, getComputedStyle(cross).color, getComputedStyle(cross).strokeWidth],
  }, {
    size: [target, target],
    corner: themed('border-top-left-radius', '--radius-control'),
    fill: 'rgba(0, 0, 0, 0)',
    cross: [small, colour('muted-foreground'), '1.75px'],
  })
  return problems
}

// A checkbox, as A draws it in each state: a box of 20 at the smallest
// corner; unchecked, the card in the control's edge, with nothing in it;
// checked, her green in its edge, with its check of 14 in the green's
// words at the board's stroke of 2.5; held, dashed and empty, its check
// grey.
export function checkboxLook(control, look) {
  const { colour, themed } = window.e2e
  const problems = []
  const want = (what, found, wanted) => {
    if (JSON.stringify(found) !== JSON.stringify(wanted)) problems.push(`${what}: ${JSON.stringify(found)}, where A gives ${JSON.stringify(wanted)}`)
  }
  const style = getComputedStyle(control)
  const box = control.getBoundingClientRect()
  want('its size', [box.width, box.height], [20, 20])
  want('its corner', style.borderTopLeftRadius, themed('border-top-left-radius', '--radius-xs'))
  want('its edge', `${style.borderTopWidth} ${style.borderTopStyle} ${style.borderTopColor}`, `1px ${look === 'held' ? 'dashed' : 'solid'} ${colour(look === 'checked' ? 'primary-edge' : 'input')}`)
  want('its fill', style.backgroundColor, { unchecked: colour('card'), checked: colour('primary'), held: 'rgba(0, 0, 0, 0)' }[look])
  const check = control.querySelector('svg')
  if (look === 'unchecked') {
    if (check) problems.push('a check drawn in an unchecked box')
    return problems
  }
  if (!check) return [...problems, 'no check drawn']
  const drawn = check.getBoundingClientRect()
  want('its check', [drawn.width, drawn.height, getComputedStyle(check).strokeWidth, getComputedStyle(check).color], [14, 14, '2.5px', colour(look === 'held' ? 'muted-foreground' : 'primary-foreground')])
  return problems
}
