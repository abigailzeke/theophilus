// What the drives of the kit's blocks read of them, each in the page, from
// computed style against the theme (window.e2e): the block's room in its
// card, and its words.

// The blocks of a card, or of what holds one: each a group of the card as
// wide as it is, padded 12 above and below its words and 16 beside them,
// and closed by the card's hairline but for the last. Those of a meter and
// of a status are the thing itself and what stands under it. A list and
// questions are padded 16 beside them once, for all their rows, so that the
// hairlines between those, and over the row that counts the rest, run from
// the start of the words to their end; and each row has its room above and
// below, 14 for a question; but none in short, where the rows are all of one
// height and what each says stands in its middle. Each block's own room is
// read from what holds its words.
export function blocksLook(root, isShort = false) {
  const { colour } = window.e2e
  const problems = []
  const card = root.matches('[data-slot=card]') ? root : root.querySelector('[data-slot=card]')
  const inner = card.getBoundingClientRect()
  const blocks = [...card.children]
  const parted = ['block-meter', 'block-status']
  // Each by what holds a row's words.
  const inRows = { 'block-list': '[data-slot=item-link]', 'block-questions': '[data-slot=block-question] > div' }
  if (!blocks.length || blocks.some((block) => !/^block-/.test(block.dataset.slot ?? ''))) problems.push(`the card holds ${blocks.map((block) => block.dataset.slot ?? block.localName).join(', ') || 'nothing'}`)
  const lines = (group) => [...group.children].forEach((each, at, all) => {
    const style = getComputedStyle(each)
    const closed = style.borderBottomWidth === '1px' && style.borderBottomStyle === 'solid' && style.borderBottomColor === colour('border-subtle')
    if (at < all.length - 1 ? !closed : style.borderBottomWidth !== '0px') problems.push(`${each.dataset.slot ?? each.localName} ${at + 1} closed by ${style.borderBottomWidth} ${style.borderBottomStyle} ${style.borderBottomColor}`)
  })
  lines(card)
  for (const block of blocks) {
    const box = block.getBoundingClientRect()
    if (Math.abs(box.left - inner.left - 1) > 0.5 || Math.abs(inner.right - 1 - box.right) > 0.5) problems.push(`${block.dataset.slot} from ${box.left} to ${box.right}, in a card from ${inner.left} to ${inner.right}`)
    const paddedOf = (room) => {
      const style = getComputedStyle(room)
      return [style.paddingTop, style.paddingRight, style.paddingBottom, style.paddingLeft].join(' ')
    }
    const said = (padded, meant) => padded === meant || problems.push(`${block.dataset.slot} padded ${padded}, not ${meant}`)
    if (block.dataset.slot in inRows) {
      const [group] = block.children
      lines(block)
      lines(group)
      said(paddedOf(block), '0px 16px 0px 16px')
      const above = isShort ? 0 : block.dataset.slot === 'block-questions' ? 14 : 12
      const rooms = [...group.querySelectorAll(inRows[block.dataset.slot])]
      if (rooms.length !== group.children.length) problems.push(`${rooms.length} rows of ${group.children.length} with room`)
      for (const room of rooms) said(paddedOf(room), `${above}px 0px ${above}px 0px`)
      const highs = [...group.children].map((row) => row.clientHeight)
      if (isShort && Math.max(...highs) - Math.min(...highs) > 1) problems.push(`rows ${highs.join(', ')} high`)
      continue
    }
    if (parted.includes(block.dataset.slot)) lines(block)
    for (const room of parted.includes(block.dataset.slot) ? block.children : [block]) said(paddedOf(room), '12px 16px 12px 16px')
  }
  return problems
}

// The words of a card's blocks: a title in the control's size and semibold,
// as a question is, but for one that is answered or of an item that is lost, in
// grey and lighter; a
// note, a value and a line of text in the text's colour, facts and names and
// what stands under a question in grey, and in short a note too, each of
// these in the small size; and what says that a question is in the message in
// the primary's colour.
export function wordsLook(root, isShort = false) {
  const { colour, themed } = window.e2e
  const problems = []
  const small = themed('font-size', '--text-sm')
  const want = (selector, meant) => {
    for (const element of root.querySelectorAll(selector)) {
      const style = getComputedStyle(element)
      const found = { size: style.fontSize, weight: style.fontWeight, colour: style.color }
      for (const [name, value] of Object.entries(meant)) if (found[name] !== value) problems.push(`${selector}: its ${name} ${found[name]}, where the theme gives ${value}`)
    }
  }
  want('[data-slot=block-text]', { size: small, weight: '400', colour: colour('foreground') })
  want('[data-slot=block-list] [data-slot=item]:not([data-state=lost]) [data-slot=item-title]', { size: themed('font-size', '--text-control'), weight: '600', colour: colour('foreground') })
  want('[data-slot=block-list] [data-slot=item][data-state=lost] [data-slot=item-title]', { size: themed('font-size', '--text-control'), weight: '500', colour: colour('muted-foreground') })
  want('[data-slot=block-list] [data-slot=item-text]', { size: small, weight: '400', colour: colour(isShort ? 'muted-foreground' : 'foreground') })
  want('[data-slot=block-list] [data-slot=item-description]', { size: small, weight: '400', colour: colour('muted-foreground') })
  want('[data-slot=block-question]:not([data-state=answered]) h3 bdi', { size: themed('font-size', '--text-control'), weight: '600', colour: colour('foreground') })
  want('[data-slot=block-question][data-state=answered] h3 bdi', { size: themed('font-size', '--text-control'), weight: '500', colour: colour('muted-foreground') })
  want('[data-slot=block-question] :is([data-slot=block-line], [data-slot=block-suggestion], [data-slot=block-reason], [data-slot=block-file])', { size: small, weight: '400', colour: colour('muted-foreground') })
  want('[data-slot=block-question][data-state=answered] [data-slot=block-stands]', { size: small, weight: '400', colour: colour('muted-foreground') })
  want('[data-slot=block-question][data-state=quoted] [data-slot=block-stands]', { size: small, weight: '500', colour: colour('primary-text') })
  want('[data-slot=block-more]', { size: themed('font-size', '--text-control'), weight: '500', colour: colour('foreground') })
  want('[data-slot=block-pairs] dt', { size: small, weight: '400', colour: colour('muted-foreground') })
  want('[data-slot=block-pairs] dd', { size: small, weight: '400', colour: colour('foreground') })
  want('[data-slot=block-status] > dl:first-child :is(dt, [data-slot=block-line])', { size: small, weight: '400', colour: colour('muted-foreground') })
  return problems
}

// The row that counts the rest of a block shown in part: as wide as the
// rows over it and 44 tall at the least, its words from the row's start and
// an arrow in grey at its end; and its ring, inside its own edge, drawn round
// more than its words.
export function moreLook(control) {
  const { colour } = window.e2e
  const problems = []
  const near = (found, meant) => Math.abs(found - meant) <= 0.5
  const [box, group] = [control, control.previousElementSibling].map((each) => each.getBoundingClientRect())
  const arrow = control.querySelector('svg')
  const mark = arrow.getBoundingClientRect()
  if (!near(box.left, group.left) || !near(box.right, group.right) || box.height < 43.5) problems.push(`${box.width} by ${box.height}, under rows ${group.width} wide`)
  if (!near(mark.width, 20) || !near(mark.right, box.right - 8) || arrow.getAttribute('aria-hidden') !== 'true' || getComputedStyle(arrow).color !== colour('muted-foreground')) problems.push(`its arrow ${mark.width} wide, ${box.right - mark.right} from its end, in ${getComputedStyle(arrow).color}`)
  return problems
}

// The ring a row's control draws on its ::after, over the whole of its row,
// where it is focused: the theme's, of 3, inside its own edge, and 3 to 1 or
// more against what is behind it.
export function rowRing(control) {
  const { colour } = window.e2e
  const problems = []
  const ring = getComputedStyle(control, '::after')
  if (document.activeElement !== control) problems.push('not focused')
  if (ring.outlineStyle !== 'solid' || ring.outlineWidth !== '3px' || ring.outlineOffset !== '-3px' || ring.outlineColor !== colour('ring')) problems.push(`its ring ${ring.outlineStyle} ${ring.outlineWidth} ${ring.outlineOffset} ${ring.outlineColor}`)
  const row = (control.closest('li') ?? control).getBoundingClientRect()
  if (Math.abs(parseFloat(ring.width) - row.width - 20) > 0.5 || Math.abs(parseFloat(ring.height) - Math.floor(row.height) + 4) > 1.5) problems.push(`its ring round ${ring.width} by ${ring.height}, its row ${row.width} by ${row.height}`)
  const against = window.kit.ratio(window.kit.parse(ring.outlineColor), window.kit.ground(control))
  if (against < 3) problems.push(`its ring ${against.toFixed(2)} to 1`)
  return problems
}

// Rows in short, in a place with a height of its own: what each says first in
// whole lines, as many as its row has room for over the line under it, three
// at the most, and ended by an ellipsis where it runs on; under it one line at
// the most, `under` of them by their slots, also ended so; and all of it in
// the middle of its row, and inside it.
export function shortLook(root, { first, under }) {
  const problems = []
  for (const [at, row] of [...root.querySelectorAll('li')].entries()) {
    const said = (what) => problems.push(`row ${at + 1}: ${what}`)
    const words = row.querySelector(first)
    const line = parseFloat(getComputedStyle(words).lineHeight)
    const lines = [...row.querySelectorAll(under)].filter((each) => !window.e2e.unseen(each))
    if (lines.length > 1 || lines.some((each) => each.getBoundingClientRect().height > 20.5)) said(`${lines.length} lines under it`)
    const [box, top, foot] = [row.getBoundingClientRect(), words.getBoundingClientRect(), (lines[0] ?? words).getBoundingClientRect()]
    const room = Math.max(1, Math.min(3, Math.floor((row.clientHeight - (lines.length ? 28 : 8) + 0.5) / line)))
    if (Math.abs(top.height / line - Math.round(top.height / line)) > 0.05 || Math.round(top.height / line) > room) said(`${top.height} tall in lines of ${line}, with room for ${room}`)
    // A word past the last line is what an ellipsis stands for.
    if (words.scrollHeight > words.clientHeight + 1 && Math.round(top.height / line) !== room) said(`cut after ${top.height / line} lines, with room for ${room}`)
    if (top.top < box.top - 0.5 || foot.bottom > box.bottom + 0.5 || Math.abs(top.top + foot.bottom - box.top - box.bottom) > 3) said(`from ${top.top - box.top} to ${box.bottom - foot.bottom} above its foot`)
  }
  return problems
}

// Every line of names and values: the name from the line's start, and the
// value, or the state's badge, to its end, whether they share the line or
// the value has one of its own.
export function endsLook(root) {
  const problems = []
  for (const dt of root.querySelectorAll('[data-slot=block-pairs] dt, [data-slot=block-status] dt')) {
    const line = dt.parentElement
    const style = getComputedStyle(line)
    const box = line.getBoundingClientRect()
    const [start, end] = [box.left + parseFloat(style.paddingLeft), box.right - parseFloat(style.paddingRight)]
    const [name, value] = [dt.getBoundingClientRect(), dt.nextElementSibling.getBoundingClientRect()]
    if (Math.abs(name.left - start) > 0.5) problems.push(`"${dt.textContent.trim().slice(0, 12)}" from ${name.left}, its line from ${start}`)
    if (Math.abs(value.right - end) > 0.5) problems.push(`the value of "${dt.textContent.trim().slice(0, 12)}" to ${value.right}, its line to ${end}`)
    if (value.top < name.bottom && value.left < name.right) problems.push(`"${dt.textContent.trim().slice(0, 12)}" and its value drawn over each other`)
  }
  return problems
}
