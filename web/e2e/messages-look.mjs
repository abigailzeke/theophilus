// The looks of the conversation's messages and notes, read in the page
// against the theme's tokens through window.e2e, for the drives that reach
// them. Each is passed to page.evaluate, and returns what differs from A's
// drawing as lines, empty when nothing does.

// Her tiles and his, in the open session or in the earlier messages:
// - his reply is one message drawn as its tiles, each A's white tile with
//   its hairline in light and the night's tile in dark, the first with its
//   corner toward him, 4 apart and lined up at the left, with his portrait
//   once, at its message size, level with the first; an earlier one's
//   tiles are pale grey with grey words, and no portrait;
// - her tile is her green, its corner toward her; an earlier one's pale
//   green with green words;
// - two messages of the open session one after the other stand 16 apart,
//   4 of the column's gap and 12 for a new speaker, and the earlier ones 4.
export function tilesLook() {
  const { colour, themed } = window.e2e
  const problems = []
  const radius = (token) => themed('border-top-left-radius', token)
  const tile = radius('--radius-tile')
  const tail = radius('--radius-tile-tail')
  const portrait = themed('width', '--spacing-portrait-message')
  const room = themed('width', '--spacing')
  const corners = (style) => [style.borderTopLeftRadius, style.borderTopRightRadius, style.borderBottomRightRadius, style.borderBottomLeftRadius]
  const edges = (style) => ['Top', 'Right', 'Bottom', 'Left'].map((side) => `${style[`border${side}Width`]} ${style[`border${side}Style`]} ${style[`border${side}Color`]}`)
  const want = (what, found, wanted) => {
    if (JSON.stringify(found) !== JSON.stringify(wanted)) problems.push(`${what}: ${JSON.stringify(found)}, where A gives ${JSON.stringify(wanted)}`)
  }
  const near = (what, found, wanted) => {
    if (Math.abs(found - wanted) > 0.5) problems.push(`${what}: ${found.toFixed(2)}, where A gives ${wanted}`)
  }
  const earlier = (element) => element.closest('[data-testid=earlier]') !== null

  for (const message of document.querySelectorAll('[data-testid=agent-message]')) {
    const quiet = earlier(message)
    const where = `${quiet ? 'an earlier' : 'a'} reply`
    const tiles = [...message.querySelectorAll('[data-testid=reply-tile]')]
    const portraits = message.querySelectorAll('[data-testid=agent-portrait]')
    if (!tiles.length) problems.push(`${where} with no tile`)
    tiles.forEach((each, index) => {
      const style = getComputedStyle(each)
      want(`${where}'s tile ${index + 1}, its fill`, style.backgroundColor, colour(quiet ? 'muted' : 'agent-tile'))
      want(`${where}'s tile ${index + 1}, its words`, style.color, colour(quiet ? 'muted-foreground' : 'agent-tile-foreground'))
      const edge = `1px solid ${quiet ? 'rgba(0, 0, 0, 0)' : colour('agent-tile-edge')}`
      want(`${where}'s tile ${index + 1}, its edges`, edges(style), [edge, edge, edge, edge])
      want(`${where}'s tile ${index + 1}, its corners`, corners(style), [!quiet && index === 0 ? tail : tile, tile, tile, tile])
      if (index) {
        const before = tiles[index - 1].getBoundingClientRect()
        const box = each.getBoundingClientRect()
        near(`${where}'s room above its tile ${index + 1}`, box.top - before.bottom, parseFloat(room))
        near(`${where}'s tile ${index + 1}, its left from the first's`, box.left - before.left, 0)
      }
    })
    if (quiet) {
      if (portraits.length) problems.push(`${where} with a portrait`)
      continue
    }
    if (portraits.length !== 1) problems.push(`${where} with ${portraits.length} portraits`)
    const face = portraits[0]?.getBoundingClientRect()
    if (face && tiles[0]) {
      want(`${where}'s portrait, its size`, [`${face.width}px`, `${face.height}px`], [portrait, portrait])
      near(`${where}'s portrait, its top from the first tile's`, face.top - tiles[0].getBoundingClientRect().top, 0)
    }
  }

  for (const message of document.querySelectorAll('[data-testid=user-message]')) {
    const quiet = earlier(message)
    const where = `${quiet ? 'an earlier' : 'a'} message of hers`
    const style = getComputedStyle(message.querySelector('[data-testid=message-text]'))
    want(`${where}, its fill`, style.backgroundColor, colour(quiet ? 'primary-subtle' : 'user-tile'))
    want(`${where}, its words`, style.color, colour(quiet ? 'primary-text' : 'user-tile-foreground'))
    want(`${where}, its corners`, corners(style), [tile, quiet ? tile : tail, tile, tile])
  }

  // Each message after another, with nothing between them but the gap.
  const messages = [...document.querySelectorAll(':is([data-testid=user-message], [data-testid=agent-message])')]
  messages.forEach((message, index) => {
    const before = messages[index - 1]
    if (!before || before.nextElementSibling !== message) return
    const apart = message.getBoundingClientRect().top - before.getBoundingClientRect().bottom
    near(`${earlier(message) ? 'two earlier messages' : 'two messages'}, the room between them`, apart, parseFloat(room) * (earlier(message) ? 1 : 4))
  })
  return problems
}

// The App's note, as A draws it: an outline in the App's edge at the
// notice's corner, on no fill, centred in the column; its words in the
// App's small words and in its tone, grey or the warning's amber, with the
// seal before them at the small icon's size, in their tone, on their line.
export function noteLook(selector, tone) {
  const { colour, themed } = window.e2e
  const problems = []
  const want = (what, found, wanted) => {
    if (JSON.stringify(found) !== JSON.stringify(wanted)) problems.push(`${what}: ${JSON.stringify(found)}, where A gives ${JSON.stringify(wanted)}`)
  }
  const notes = document.querySelectorAll(selector)
  if (!notes.length) problems.push(`no note at ${selector}`)
  for (const note of notes) {
    const style = getComputedStyle(note)
    const edge = `1px solid ${colour('app-edge')}`
    const where = `the note "${note.textContent.trim().slice(0, 30)}"`
    want(`${where}, its edges`, ['Top', 'Right', 'Bottom', 'Left'].map((side) => `${style[`border${side}Width`]} ${style[`border${side}Style`]} ${style[`border${side}Color`]}`), [edge, edge, edge, edge])
    want(`${where}, its corner`, style.borderTopLeftRadius, themed('border-top-left-radius', '--radius-notice'))
    want(`${where}, its fill`, style.backgroundColor, colour('app-fill'))
    want(`${where}, its words`, [style.color, style.fontSize], [colour(tone), themed('font-size', '--text-sm')])
    const view = note.parentElement.getBoundingClientRect()
    const box = note.getBoundingClientRect()
    if (Math.abs(box.left - view.left - (view.right - box.right)) > 1) problems.push(`${where} is not centred: ${box.left - view.left} and ${view.right - box.right}`)
    const seal = note.querySelector('[data-testid=app-seal]')
    if (!seal) {
      problems.push(`${where} has no seal`)
      continue
    }
    const mark = seal.getBoundingClientRect()
    const small = themed('width', '--spacing-icon-sm')
    want(`${where}, its seal's size`, [`${mark.width}px`, `${mark.height}px`], [small, small])
    want(`${where}, its seal's ink`, getComputedStyle(seal).color, colour(tone === 'warning' ? 'warning' : 'app-mark'))
    // On the line of the words after it, its foot at the foot of their
    // letters.
    const range = document.createRange()
    range.setStart(seal.nextSibling, 0)
    range.setEnd(seal.nextSibling, 1)
    const letter = range.getBoundingClientRect()
    if (Math.abs(mark.bottom - letter.bottom) > 1.5) problems.push(`${where}, its seal's foot ${mark.bottom.toFixed(1)} from its words' ${letter.bottom.toFixed(1)}`)
  }
  return problems
}

// A button's face, as the kit's held and plain pills give it: at rest, a's
// plain pill, the card under its control edge, or none under no edge for a
// pill drawn on the ground; held, no fill, its edge dashed and its words
// grey; and focused by the keyboard, the theme's ring round it.
export function faceLook(selector, state) {
  const { colour, themed } = window.e2e
  const button = document.querySelector(selector)
  if (!button) return [`no button at ${selector}`]
  const style = getComputedStyle(button)
  const found = {
    fill: style.backgroundColor,
    edge: `${style.borderTopWidth} ${style.borderTopStyle} ${style.borderTopColor}`,
    words: style.color,
    corner: style.borderTopLeftRadius,
  }
  const ring = `${style.outlineWidth} ${style.outlineStyle} ${style.outlineColor}`
  const control = colour('input')
  const wanted = {
    rest: { fill: colour('card'), edge: `1px solid ${control}`, words: colour('foreground'), corner: themed('border-top-left-radius', '--radius-control') },
    ground: { fill: 'rgba(0, 0, 0, 0)', edge: `1px solid ${control}`, words: colour('foreground'), corner: themed('border-top-left-radius', '--radius-control') },
    held: { fill: 'rgba(0, 0, 0, 0)', edge: `1px dashed ${control}`, words: colour('muted-foreground'), corner: themed('border-top-left-radius', '--radius-control') },
  }
  const problems = []
  if (state === 'focused') {
    if (ring !== `3px solid ${colour('ring')}`) problems.push(`${selector}, focused: its ring ${ring}`)
    return problems
  }
  if (JSON.stringify(found) !== JSON.stringify(wanted[state])) problems.push(`${selector}, ${state}: ${JSON.stringify(found)}, where the kit gives ${JSON.stringify(wanted[state])}`)
  return problems
}

// The suggested answers: A's pills drawn on the ground, each its words
// centred and whole inside it, and at a phone's width each wrapping its
// words onto a second line.
export function answersLook() {
  const problems = []
  const answers = [...document.querySelectorAll('[data-testid=suggested-answers] button')]
  if (answers.length !== 3) problems.push(`${answers.length} answers`)
  const phone = window.innerWidth < 768
  for (const answer of answers) {
    const style = getComputedStyle(answer)
    const words = answer.textContent.trim().slice(0, 20)
    if (style.textAlign !== 'center' || style.whiteSpace !== 'normal') problems.push(`"${words}": ${style.textAlign}, ${style.whiteSpace}`)
    if (answer.scrollWidth > answer.clientWidth + 1) problems.push(`"${words}" holds ${answer.scrollWidth} in ${answer.clientWidth}`)
    const range = document.createRange()
    range.selectNodeContents(answer)
    const lines = new Set([...range.getClientRects()].map((rect) => Math.round(rect.top))).size
    if (phone && lines < 2) problems.push(`"${words}" takes ${lines} line at ${window.innerWidth}, where it wraps`)
  }
  return problems
}

// A message's failure, as A draws it: the App's sentence under her tile,
// on her side, its right edge on her tile's, in the small words, red with
// its icon at the small icon's size before it, or in the warning's amber
// while the message waits; and its button, if any, at the right under it.
export function failureLook() {
  const { colour, themed } = window.e2e
  const problems = []
  const failures = document.querySelectorAll('[data-testid=message-failure]')
  if (!failures.length) problems.push('no failure')
  for (const failure of failures) {
    const sentence = failure.querySelector('p')
    const style = getComputedStyle(sentence)
    const tone = colour(failure.dataset.state === 'waiting' ? 'warning' : 'destructive')
    const found = { words: style.color, size: style.fontSize, align: style.textAlign }
    const wanted = { words: tone, size: themed('font-size', '--text-sm'), align: 'right' }
    if (JSON.stringify(found) !== JSON.stringify(wanted)) problems.push(`the sentence "${sentence.textContent.trim().slice(0, 30)}": ${JSON.stringify(found)}, where A gives ${JSON.stringify(wanted)}`)
    const icon = sentence.querySelector('svg')?.getBoundingClientRect()
    const small = parseFloat(themed('width', '--spacing-icon-sm'))
    if (!icon || icon.width !== small || icon.height !== small || getComputedStyle(sentence.querySelector('svg')).color !== tone) problems.push(`the sentence's icon: ${JSON.stringify(icon)}`)
    const tile = failure.closest('[data-testid=user-message]').querySelector('[data-testid=message-text]').getBoundingClientRect()
    const right = (element) => element.getBoundingClientRect().right
    if (Math.abs(right(sentence) - tile.right) > 0.5) problems.push(`the sentence ends at ${right(sentence)}, her tile at ${tile.right}`)
    const button = failure.querySelector('button')
    if (button && Math.abs(right(button) - tile.right) > 0.5) problems.push(`its button ends at ${right(button)}, her tile at ${tile.right}`)
  }
  return problems
}
