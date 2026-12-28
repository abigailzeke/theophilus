// The looks of the conversation's messages and notes, read in the page
// against the theme's tokens through window.e2e, for the drives that reach
// them. Each is passed to page.evaluate, and returns what differs from A's
// drawing as lines, empty when nothing does; and focusByKeyboard, which
// puts the keyboard's focus on a control before its look is read.

// Moves the keyboard's focus to a control by Tab, from the control before
// it, and lets the kit's transition of its ring end.
export async function focusByKeyboard(page, selector) {
  await page.$eval(selector, (control) => {
    const all = [...document.querySelectorAll('button, [href], input, textarea, [tabindex]:not([tabindex="-1"])')]
    all[all.indexOf(control) - 1]?.focus()
  })
  await page.keyboard.press('Tab')
  await new Promise((resolve) => setTimeout(resolve, 300))
}

// Her tiles and his, in the open session or in the earlier messages:
// - his reply is one message drawn as its tiles, each A's white tile with
//   its hairline in light and the night's tile in dark, the first with its
//   corner toward him, 4 apart and lined up at the left; an earlier one's
//   tiles are pale grey with grey words;
// - her tile is her green, its corner toward her; an earlier one's pale
//   green with green words;
// - every tile padded 10 above and below and 14 at its sides;
// - two messages of the open session one after the other stand 16 apart,
//   4 of the column's gap and 12 for a new speaker, and the earlier ones 4.
export function tilesLook() {
  const { colour, themed } = window.e2e
  const problems = []
  const radius = (token) => themed('border-top-left-radius', token)
  const tile = radius('--radius-tile')
  const tail = radius('--radius-tile-tail')
  const room = themed('width', '--spacing')
  const padding = [2.5, 3.5, 2.5, 3.5].map((steps) => `${steps * parseFloat(room)}px`)
  const padded = (style) => [style.paddingTop, style.paddingRight, style.paddingBottom, style.paddingLeft]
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
    const tiles = [...message.querySelectorAll('[data-testid=reply-tile], [data-testid=empty-reply]')]
    if (!tiles.length) problems.push(`${where} with no tile`)
    tiles.forEach((each, index) => {
      const style = getComputedStyle(each)
      want(`${where}'s tile ${index + 1}, its fill`, style.backgroundColor, colour(quiet ? 'muted' : 'agent-tile'))
      want(`${where}'s tile ${index + 1}, its words`, style.color, colour(quiet ? 'muted-foreground' : 'agent-tile-foreground'))
      const edge = `1px solid ${quiet ? 'rgba(0, 0, 0, 0)' : colour('agent-tile-edge')}`
      want(`${where}'s tile ${index + 1}, its edges`, edges(style), [edge, edge, edge, edge])
      want(`${where}'s tile ${index + 1}, its corners`, corners(style), [!quiet && index === 0 ? tail : tile, tile, tile, tile])
      want(`${where}'s tile ${index + 1}, its padding`, padded(style), padding)
      if (index) {
        const before = tiles[index - 1].getBoundingClientRect()
        const box = each.getBoundingClientRect()
        near(`${where}'s room above its tile ${index + 1}`, box.top - before.bottom, parseFloat(room))
        near(`${where}'s tile ${index + 1}, its left from the first's`, box.left - before.left, 0)
      }
    })
  }

  for (const message of document.querySelectorAll('[data-testid=user-message]')) {
    const quiet = earlier(message)
    const where = `${quiet ? 'an earlier' : 'a'} message of hers`
    const style = getComputedStyle(message.querySelector('[data-testid=message-text]'))
    want(`${where}, its fill`, style.backgroundColor, colour(quiet ? 'primary-subtle' : 'user-tile'))
    want(`${where}, its words`, style.color, colour(quiet ? 'primary-text' : 'user-tile-foreground'))
    want(`${where}, its corners`, corners(style), [tile, quiet ? tile : tail, tile, tile])
    want(`${where}, its padding`, padded(style), padding)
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

// Where his replies stand, now that none carries a portrait, in every
// state a reply is in, open or earlier: no portrait in it; each of its
// tiles beginning where the column's room begins, the edge her messages
// stand against on the other side; its three dots where a tile's words
// begin, past the tile's edge and its padding, and the words of its time,
// at rest or in its menu, 4 in, as hers are 4 in from her edge; no tile
// wider than a reply reaches, 90% of that room, as A draws a reply's row;
// and a tile whose paragraph its width breaks onto a second line reaching
// it.
export function repliesLook() {
  const step = parseFloat(window.e2e.themed('width', '--spacing'))
  const problems = []
  const near = (what, found, wanted) => {
    if (Math.abs(found - wanted) > 0.5) problems.push(`${what}: ${found.toFixed(2)}, where A gives ${wanted.toFixed(2)}`)
  }
  const wordsLeft = (element) => {
    const range = document.createRange()
    range.selectNodeContents(element)
    return range.getBoundingClientRect().left
  }
  const replies = [...document.querySelectorAll('[data-testid=agent-message]')]
  if (!replies.length) problems.push('no reply')
  replies.forEach((message, index) => {
    const where = `${message.closest('[data-testid=earlier]') ? 'earlier ' : ''}reply ${index + 1}`
    if (message.querySelector('[data-testid=agent-portrait]')) problems.push(`${where} with a portrait`)
    // The column's room: the box her messages and his stand in, inside
    // its padding.
    const column = message.parentElement
    const style = getComputedStyle(column)
    const left = column.getBoundingClientRect().left + column.clientLeft + parseFloat(style.paddingLeft)
    const reach = 0.9 * (column.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight))
    const tiles = [...message.querySelectorAll('[data-testid=reply-tile], [data-testid=empty-reply], [data-testid=typing]')]
    const dot = message.querySelector('[data-slot=typing-dot]')
    if (!tiles.length) problems.push(`${where} with nothing drawn`)
    tiles.forEach((tile, at) => {
      const box = tile.getBoundingClientRect()
      near(`${where}'s tile ${at + 1}, its left from the column's room`, box.left - left, 0)
      if (box.width > reach + 0.5) problems.push(`${where}'s tile ${at + 1} is ${box.width.toFixed(2)} wide, past a reply's reach of ${reach.toFixed(2)}`)
      const broken = [...tile.querySelectorAll('p')].some((paragraph) => !paragraph.querySelector('br') && paragraph.getBoundingClientRect().height > 1.5 * parseFloat(getComputedStyle(paragraph).lineHeight))
      if (broken) near(`${where}'s tile ${at + 1}, its words broken by its width, its width`, box.width, reach)
    })
    if (dot) near(`${where}'s dots, the first from the column's room`, dot.getBoundingClientRect().left - left, 1 + 3.5 * step)
    for (const time of message.querySelectorAll('time')) near(`${where}'s time, its words from the column's room`, wordsLeft(time) - left, step)
  })
  return problems
}

// A reply's formatting, a messenger's:
// - no reply holds a heading or a rule; each heading a reply was written
//   with, its words given in `headings`, is a line of its own in the
//   reply's bold, in every other respect as the words of its paragraphs
//   are, and 8 from the block after it, as any two blocks of a tile stand;
// - a link has the weight of the words it stands in, bold or not;
// - a quotation has A's bar and A's grey, its words upright and at the
//   tile's weight, but for the italics it was written with;
// - an item's words stand in a block; two blocks of an item stand 4 apart,
//   as two items do, and two of a quotation 8, whether or not a rule was
//   written between them;
// - two tiles stand 4 apart, whether a rule or a paragraph cut them.
// The replies read hold a link in bold and one that is not, and an item and
// a quotation of two paragraphs each, the quotation's with italics and
// with a quotation inside it.
export function formattingLook(headings) {
  const { colour, themed } = window.e2e
  const step = parseFloat(themed('width', '--spacing'))
  const problems = []
  const near = (what, found, wanted) => {
    if (Math.abs(found - wanted) > 0.5) problems.push(`${what}: ${found.toFixed(2)}, where A gives ${wanted}`)
  }
  const want = (what, found, wanted) => {
    if (JSON.stringify(found) !== JSON.stringify(wanted)) problems.push(`${what}: ${JSON.stringify(found)}, where A gives ${JSON.stringify(wanted)}`)
  }
  const apart = (above, below) => below.getBoundingClientRect().top - above.getBoundingClientRect().bottom
  const face = (element) => {
    const style = getComputedStyle(element)
    return JSON.stringify([style.fontFamily, style.fontSize, style.lineHeight, style.letterSpacing, style.fontStyle, style.color])
  }
  const replies = [...document.querySelectorAll('[data-testid=reply-text]')]
  for (const each of replies.flatMap((reply) => [...reply.querySelectorAll('h1, h2, h3, h4, h5, h6, hr')])) problems.push(`a ${each.localName} in a reply: "${each.textContent.trim()}"`)
  for (const words of headings) {
    const line = replies.flatMap((reply) => [...reply.querySelectorAll('p')]).find((each) => each.textContent.trim() === words)
    const bold = line?.querySelector('strong')
    const reply = line?.closest('[data-testid=reply-text]')
    const plain = reply && [...reply.querySelectorAll('p')].find((each) => !each.querySelector('strong') && !each.closest('blockquote'))
    const other = reply?.querySelector('li strong')
    if (!bold || bold.textContent.trim() !== words || !plain || !other) {
      problems.push(`"${words}" is no line in bold, or its reply has no plain paragraph and no other bold to hold it to`)
      continue
    }
    if (face(bold) !== face(plain)) problems.push(`"${words}" in ${face(bold)}, where the words round it are in ${face(plain)}`)
    const [weight, wanted, normal] = [bold, other, plain].map((each) => getComputedStyle(each).fontWeight)
    if (weight !== wanted || weight === normal) problems.push(`"${words}" in the weight ${weight}, where the reply's bold is ${wanted} and its words ${normal}`)
    if (line.nextElementSibling) near(`"${words}", the room under it`, apart(line, line.nextElementSibling), 2 * step)
    if (line.previousElementSibling) near(`"${words}", the room above it`, apart(line.previousElementSibling, line), 2 * step)
  }
  const found = (selector) => replies.flatMap((reply) => [...reply.querySelectorAll(selector)])
  const said = (element) => `"${element.textContent.trim().slice(0, 30)}"`
  for (const held of ['strong a', 'p > a', 'blockquote > p + p', 'blockquote em', 'blockquote blockquote', 'li > p + p']) if (!found(held).length) problems.push(`no reply holds ${held}`)
  for (const link of found('a')) want(`the link ${said(link)}, its weight`, getComputedStyle(link).fontWeight, getComputedStyle(link.parentElement).fontWeight)
  for (const quote of found('blockquote')) {
    const style = getComputedStyle(quote)
    const tile = getComputedStyle(quote.closest('[data-testid=reply-tile]'))
    want(`the quotation ${said(quote)}, its bar`, `${style.borderLeftWidth} ${style.borderLeftStyle} ${style.borderLeftColor}`, `${step}px solid ${colour('border')}`)
    want(`the quotation ${said(quote)}, its words`, [style.color, style.fontStyle, style.fontWeight], [colour('muted-foreground'), 'normal', tile.fontWeight])
  }
  for (const words of found('blockquote em')) want(`the italics ${said(words)} of a quotation`, [words, words.parentElement].map((each) => getComputedStyle(each).fontStyle), ['italic', 'normal'])
  for (const item of found('li')) {
    const bare = [...item.childNodes].filter((node) => node.nodeType === Node.TEXT_NODE && node.textContent.trim())
    if (bare.length) problems.push(`the item ${said(item)} holds words that stand in no block`)
  }
  const rooms = (holders, room) => {
    for (const each of holders) [...each.children].slice(1).forEach((below, index) => near(`the room above ${said(below)} in a ${each.dataset.testid ?? each.localName}`, apart(each.children[index], below), room))
  }
  rooms(replies, step)
  rooms(found('ul, ol, li'), step)
  rooms(found('blockquote'), 2 * step)
  return problems
}

// A message of hers written with every mark a bubble draws, `TYPED`: each
// is one tile, and in it
// - every mark is in the colour of her words, bold, a link, where it goes, a
//   list's marks, a quotation and its bar, and a link's ring while it has
//   the focus; an earlier session's are a reply's, on her pale green;
// - code, a word of it or a block, has the bed that A gives it on each of her
//   greens, which the eye can tell from her tile: 1.15 to 1 from it at the
//   least. It has a reply's shape: a word's the smallest corner and 4 at its
//   sides, and a block's the well's corner;
// - a line she typed begins where the one before it does, one under a
//   quotation where her words do and not where the quotation's do, and a
//   blank line is one line's height, whatever stands on either side of it;
// - a blank line in a quotation gives that room alone too, and one in a list
//   the 4 that two items stand apart as well, above it and below;
// - an item's number stands whole inside the tile, however long it is, and
//   one the browser would draw otherwise is drawn as she typed it, once, the
//   browser's own not under it, and ends where its item begins, on its line.
export const TYPED = [
  'The **Duomo**, *early*, ~~at 9:30~~ at `8:15`,',
  'and [the site](https://example.com/a).',
  '',
  'Bring:',
  '- Water',
  '- Bread',
  '',
  '2026. A long number',
  '',
  '> Open daily.',
  'We go at nine.',
  '',
  '```',
  'make test',
  'make build',
  '```',
  '> One day.',
  '> ',
  '> Another.',
  '01) An item',
  '',
  '    - inside it',
  '02) The next',
  '',
  '3) The last',
].join('\n')
export function typedLook() {
  const { colour, stands, themed } = window.e2e
  const problems = []
  const want = (what, found, wanted) => {
    if (JSON.stringify(found) !== JSON.stringify(wanted)) problems.push(`${what}: ${JSON.stringify(found)}, where the brief gives ${JSON.stringify(wanted)}`)
  }
  const messages = [...document.querySelectorAll('[data-testid=user-message]')].filter((message) => message.querySelector('blockquote'))
  if (!messages.length) problems.push('no message of hers with a quotation')
  for (const message of messages) {
    const quiet = message.closest('[data-testid=earlier]') !== null
    const where = `${quiet ? 'an earlier' : 'a'} message of hers`
    const [tile, ...more] = message.querySelectorAll('[data-testid=message-text]')
    if (more.length) problems.push(`${where} in ${more.length + 1} tiles`)
    const at = (selector) => tile.querySelector(selector)
    const style = (selector, part) => getComputedStyle(at(selector), part)
    const words = colour(quiet ? 'primary-text' : 'user-tile-foreground')
    const grey = quiet ? colour('muted-foreground') : words
    const bed = colour(quiet ? 'user-tile-quiet-sunken' : 'user-tile-sunken')
    for (const mark of ['p', 'strong', 'em', 's', 'p > code', 'pre code', 'a']) want(`${where}, its ${mark}`, style(mark).color, words)
    for (const [mark, part] of [['[data-testid=link-to]'], ['ul > li', '::marker'], ['ol > li', '::marker'], ['blockquote p']]) want(`${where}, its ${mark}${part ?? ''}`, style(mark, part).color, grey)
    want(`${where}, its quotation's bar`, style('blockquote').borderLeftColor, quiet ? colour('border') : words)
    for (const mark of ['p > code', 'pre']) {
      want(`${where}, the bed of its ${mark}`, style(mark).backgroundColor, bed)
      if (stands(at(mark)) < 1.15) problems.push(`${where}, the bed of its ${mark}: ${stands(at(mark)).toFixed(2)} from her tile, under 1.15`)
    }
    want(`${where}, the shape of its beds`, [style('p > code').borderTopLeftRadius, style('p > code').paddingLeft, style('pre').borderTopLeftRadius], [themed('border-top-left-radius', '--radius-xs'), themed('width', '--spacing'), themed('border-top-left-radius', '--radius-well')])
    const focused = document.activeElement
    at('a').focus({ preventScroll: true })
    want(`${where}, the ring of its link`, style('a').outlineColor, quiet ? colour('ring') : words)
    at('a').blur()
    focused.focus({ preventScroll: true })
    const line = parseFloat(themed('line-height', '--text-base--line-height'))
    const step = parseFloat(themed('width', '--spacing'))
    const blocks = [...at('[data-testid=user-text]').children]
    const [first] = blocks
    const typed = document.createTreeWalker(first, NodeFilter.SHOW_TEXT)
    while (typed.nextNode() && !typed.currentNode.data.includes('\nand')) continue
    const under = document.createRange()
    under.setStart(typed.currentNode, typed.currentNode.data.indexOf('\nand') + 1)
    under.setEnd(typed.currentNode, typed.currentNode.data.indexOf('\nand') + 4)
    want(`${where}, where its second line begins`, Math.round(under.getBoundingClientRect().left - first.getBoundingClientRect().left), 0)
    const answer = at('blockquote').nextElementSibling
    want(`${where}, the line under its quotation`, [at('blockquote').textContent.trim(), answer.textContent, Math.round(answer.getBoundingClientRect().left - first.getBoundingClientRect().left)], ['Open daily.', 'We go at nine.', 0])
    const rooms = blocks.flatMap((block, index) => (block.textContent.trim() ? [] : [blocks[index + 1].getBoundingClientRect().top - blocks[index - 1].getBoundingClientRect().bottom]))
    want(`${where}, the room each of its blank lines gives`, rooms.map(Math.round), [line, line, line, line])
    const between = (above, below) => Math.round(below.getBoundingClientRect().top - above.getBoundingClientRect().bottom)
    const quoted = at('blockquote:has(div)').children
    const items = [...at('[data-number]').parentElement.children]
    want(`${where}, the room of a blank line in a quotation, in an item and between two`, [
      between(quoted[0], quoted[2]),
      between(items[0].querySelector('p'), items[0].querySelector('ul')),
      between(items[1].querySelector('p'), items[2].querySelector('p')),
    ], [line, line + 2 * step, line + 2 * step])
    want(`${where}, the numbers she gave, the browser's own under each, and how far each ends from its item and stands from its line`, items.map((item) => {
      const number = getComputedStyle(item, '::before')
      return [number.content, getComputedStyle(item).listStyleType, Math.round(parseFloat(number.left) + parseFloat(number.width)), parseFloat(number.top)]
    }), ['"01) "', '"02) "', '"3) "'].map((number) => [number, 'none', 0, 0]))
    const pen = document.createElement('canvas').getContext('2d')
    pen.font = style('ol > li').font
    const room = at('ol > li').getBoundingClientRect().left - pen.measureText('2026. ').width - tile.getBoundingClientRect().left
    if (room < 0) problems.push(`${where}, its number 2026 begins ${(-room).toFixed(1)} outside its tile`)
  }
  return problems
}

// A message of hers that answers questions, `ANSWERED`, as the App writes one:
// - a question is drawn as it was asked, no mark in it read, over its answer;
// - an answer that begins with > is a quotation of its own, and no more of its
//   question;
// - each line has the direction of its own words: a question in Arabic begins
//   at the right, its last mark at its left end, and the answer in English
//   under it at the left; and every quotation's bar is at the left.
export const ANSWERED = [
  '> Is \\_\\_init\\_\\_.py kept?\nYes, it is.',
  '> How many are coming?\n\n> 5 people',
  '> هل نلتقي عند الميناء؟\nYes, at nine.',
].join('\n\n')
export function answeredLook() {
  const problems = []
  const want = (what, found, wanted) => {
    if (JSON.stringify(found) !== JSON.stringify(wanted)) problems.push(`${what}: ${JSON.stringify(found)}, where the brief gives ${JSON.stringify(wanted)}`)
  }
  const messages = [...document.querySelectorAll('[data-testid=user-message]')]
  if (!messages.length) problems.push('no message of hers')
  for (const message of messages) {
    const where = `${message.closest('[data-testid=earlier]') ? 'an earlier' : 'a'} message of hers`
    const said = message.querySelector('[data-testid=user-text]')
    const quotations = [...said.querySelectorAll('blockquote')]
    want(`${where}, its questions, and the answer that is a quotation too`, quotations.map((each) => each.textContent.trim()), ['Is __init__.py kept?', 'How many are coming?', '5 people', 'هل نلتقي عند الميناء؟'])
    want(`${where}, the marks read in them`, said.querySelectorAll('blockquote :not(p)').length, 0)
    want(`${where}, the answers under them`, quotations.map((each) => each.nextElementSibling?.textContent.trim()), ['Yes, it is.', '', '', 'Yes, at nine.'])
    const left = (element) => Math.round(element.getBoundingClientRect().left - said.getBoundingClientRect().left)
    want(`${where}, where each quotation's bar stands`, quotations.map((each) => [left(each), parseFloat(getComputedStyle(each).borderLeftWidth) > 0]), quotations.map(() => [0, true]))
    // A letter of a paragraph, by its place in it, as far as it stands from the
    // paragraph's own left and right.
    const letter = (paragraph, at) => {
      const range = document.createRange()
      range.setStart(paragraph.firstChild, at)
      range.setEnd(paragraph.firstChild, at + 1)
      const [{ left, right }, room] = [range.getBoundingClientRect(), paragraph.getBoundingClientRect()]
      return { left: Math.round(left - room.left), right: Math.round(room.right - right) }
    }
    const asked = quotations.at(-1).querySelector('p')
    const [first, last] = [0, asked.textContent.length - 1].map((at) => letter(asked, at))
    want(`${where}, how far its question in Arabic begins from the right`, first.right, 0)
    if (last.left >= first.left) problems.push(`${where}, its question in Arabic: its last mark stands at ${last.left}, and its first letter at ${first.left}`)
    want(`${where}, how far the answer in English begins from the left`, letter(quotations.at(-1).nextElementSibling, 0).left, 0)
  }
  return problems
}

// How wide her bubbles stand: each against the edge of the column's room on
// her side, none wider than 82% of that room, and one of a word or a line of
// code too long for it exactly that wide. The page holds one of each.
export const TOO_LONG = ['Pneumonoultramicroscopicsilicovolcanoconiosis'.repeat(9), `\`\`\`\ncurl https://example.com/${'itinerary-'.repeat(20)}\n\`\`\``]
export function herWidthLook() {
  const problems = []
  let full = 0
  for (const message of document.querySelectorAll('[data-testid=user-message]')) {
    const column = message.parentElement
    const style = getComputedStyle(column)
    const box = column.getBoundingClientRect()
    const right = box.right - parseFloat(style.paddingRight)
    const reach = 0.82 * (column.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight))
    const tile = message.querySelector('[data-testid=message-text]')
    const { width, right: edge } = tile.getBoundingClientRect()
    const said = `her bubble "${tile.querySelector('[data-testid=user-text]').textContent.trim().slice(0, 20)}"`
    if (Math.abs(edge - right) > 0.5) problems.push(`${said} ends at ${edge.toFixed(1)}, where the column's room ends at ${right.toFixed(1)}`)
    if (width > reach + 0.5) problems.push(`${said} is ${width.toFixed(1)} wide, past ${reach.toFixed(1)}`)
    if (Math.abs(width - reach) <= 0.5) full += 1
  }
  if (full < 2) problems.push(`${full} of her bubbles as wide as they may be, where two hold what is too long for one`)
  return problems
}

// Where each link leads, as the eye reads it, line by line and each line from
// left to right: the words of the link and then its host, letter by letter,
// with nothing else of their block among them, whatever turns the words round
// them. TURNED turns them: by words that read from right to left, in a link
// and round it; and by each of Unicode's marks of direction, a false host
// beside each link: in a link's words, where two of U+2069 would first close
// the boxes that hold the link and its host together; before a link that is
// broken over two lines, by its writer or by a phone's width; and after one.
const DIRECTION = [0x061c, 0x200e, 0x200f, 0x202a, 0x202b, 0x202c, 0x202d, 0x202e, 0x2066, 0x2067, 0x2068, 0x2069].map((code) => String.fromCodePoint(code).repeat(3))
export const TURNED = [
  'אבג [דהו](http://127.0.0.1/x) זחט',
  ...DIRECTION.flatMap((marks) => [
    `[bank\u2069\u2069${marks}](https://evil.example/x)(192.0.2.1)${marks}`,
    `${marks}(192.0.2.1)[bank\\\n](https://evil.example/x)${marks}`,
    `${marks}(192.0.2.1)[Your own bank, the one you know](https://evil.example/x)${marks}`,
    `[bank](https://evil.example/x)${marks}(192.0.2.1)${marks}`,
  ]),
].join('\n\n')
export function hostsLook() {
  const problems = []
  const hosts = [...document.querySelectorAll('[data-testid=link-to]')]
  for (const host of hosts) {
    const link = host.previousElementSibling
    const letters = []
    const words = document.createTreeWalker(host.closest('p'), NodeFilter.SHOW_TEXT)
    while (words.nextNode()) {
      const { currentNode: node } = words
      for (const { 0: letter, index } of node.data.matchAll(/\S/g)) {
        const range = document.createRange()
        range.setStart(node, index)
        range.setEnd(node, index + 1)
        const { width, left, top, bottom } = range.getBoundingClientRect()
        if (width) letters.push({ letter, of: host.contains(node) ? 'host' : link.contains(node) ? 'link' : 'words', left, middle: (top + bottom) / 2 })
      }
    }
    letters.sort((one, other) => one.middle - other.middle)
    const lines = Map.groupBy(letters, ({ middle }) => letters.find((first) => middle - first.middle < 10))
    const read = [...lines.values()].flatMap((line) => line.sort((one, other) => one.left - other.left))
    const from = read.findIndex(({ of }) => of === 'link')
    const after = read.slice(from).findIndex(({ of }) => of !== 'link')
    const said = host.textContent.replace(/\s/g, '')
    const next = read.slice(from + after, from + after + said.length)
    if (from < 0 || next.some(({ of }) => of !== 'host') || next.map(({ letter }) => letter).join('') !== said) problems.push(`the link to ${said} is read as "${read.map(({ letter }) => letter).join('')}"`)
  }
  return hosts.length ? problems : ['no link with its host']
}

// The lines of a block of code each begin where the first does, in a reply
// and in a message of hers. The page holds a block of two lines at the least.
export function codeLinesLook() {
  const problems = []
  let held = 0
  for (const code of document.querySelectorAll('[data-testid=message-text] pre > code')) {
    const words = code.firstChild
    const starts = [...words.data.matchAll(/^(?=\S)/gm)].map(({ index }) => {
      const letter = document.createRange()
      letter.setStart(words, index)
      letter.setEnd(words, index + 1)
      return Math.round(letter.getBoundingClientRect().left * 10) / 10
    })
    if (starts.length > 1) held += 1
    if (starts.some((start) => start !== starts[0])) problems.push(`the lines of "${words.data.trim().slice(0, 30)}" begin at ${starts.join(', ')}`)
  }
  return held ? problems : ['no block of code of two lines']
}

// The day's headings and the times, as A draws them: a heading centred in
// the App's small grey words, its day in the text's colour and weight; a
// time in the small grey words, its figures of one width.
export function marksLook() {
  const { colour, themed } = window.e2e
  const problems = []
  const small = themed('font-size', '--text-xs')
  for (const day of document.querySelectorAll('[data-testid=day]')) {
    const style = getComputedStyle(day)
    const name = getComputedStyle(day.querySelector('b'))
    const found = [style.fontSize, style.color, style.fontWeight, name.color, name.fontWeight]
    const wanted = [small, colour('muted-foreground'), '400', colour('foreground'), '600']
    if (JSON.stringify(found) !== JSON.stringify(wanted)) problems.push(`the day "${day.textContent.trim()}": ${JSON.stringify(found)}, where A gives ${JSON.stringify(wanted)}`)
    const view = day.parentElement.getBoundingClientRect()
    const box = day.getBoundingClientRect()
    if (Math.abs(box.left - view.left - (view.right - box.right)) > 1) problems.push(`the day "${day.textContent.trim()}" is not centred`)
  }
  for (const stamp of document.querySelectorAll('[data-testid=stamp]')) {
    const style = getComputedStyle(stamp)
    const found = [style.fontSize, style.color, style.fontVariantNumeric]
    const wanted = [small, colour('muted-foreground'), 'tabular-nums']
    if (JSON.stringify(found) !== JSON.stringify(wanted)) problems.push(`the time "${stamp.textContent.trim()}": ${JSON.stringify(found)}, where A gives ${JSON.stringify(wanted)}`)
  }
  return problems
}

// The App's note, as A draws it: an outline in the App's edge at the
// notice's corner, on no fill, centred in the column; its words in the
// App's small words and in its tone, grey or the warning's amber, with the
// seal before them at the small icon's size, in their tone, on their line.
// The notes read are those at `selector` whose words hold `words`.
export function noteLook(selector, tone, words = '') {
  const { colour, themed } = window.e2e
  const problems = []
  const want = (what, found, wanted) => {
    if (JSON.stringify(found) !== JSON.stringify(wanted)) problems.push(`${what}: ${JSON.stringify(found)}, where A gives ${JSON.stringify(wanted)}`)
  }
  const notes = [...document.querySelectorAll(selector)].filter((note) => note.textContent.includes(words))
  if (!notes.length) problems.push(`no note at ${selector} that says "${words}"`)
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
    // On the line of the first words after it, its foot at the foot of
    // their letters.
    const walker = document.createTreeWalker(seal.parentElement, NodeFilter.SHOW_TEXT)
    let words = walker.nextNode()
    while (words && (!words.textContent.trim() || !(seal.compareDocumentPosition(words) & Node.DOCUMENT_POSITION_FOLLOWING))) words = walker.nextNode()
    const range = document.createRange()
    range.setStart(words, words.textContent.search(/\S/))
    range.setEnd(words, words.textContent.search(/\S/) + 1)
    const letter = range.getBoundingClientRect()
    if (Math.abs(mark.bottom - letter.bottom) > 1.5) problems.push(`${where}, its seal's foot ${mark.bottom.toFixed(1)} from its words' ${letter.bottom.toFixed(1)}`)
  }
  return problems
}

// A button's face, as the kit's held, plain and green pills give it: at
// rest, a's plain pill, the card under its control edge, or none under no
// edge for a pill drawn on the ground; green, her green in its edge with
// the green's own words; held, no fill, its edge dashed and its words grey;
// and focused by the keyboard, the theme's ring round it.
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
  // A round button draws its ring on its face.
  const face = button.matches('[data-size^=round]') ? getComputedStyle(button, '::before') : style
  const ring = `${face.outlineWidth} ${face.outlineStyle} ${face.outlineColor}`
  const control = colour('input')
  const wanted = {
    rest: { fill: colour('card'), edge: `1px solid ${control}`, words: colour('foreground'), corner: themed('border-top-left-radius', '--radius-control') },
    ground: { fill: 'rgba(0, 0, 0, 0)', edge: `1px solid ${control}`, words: colour('foreground'), corner: themed('border-top-left-radius', '--radius-control') },
    green: { fill: colour('primary'), edge: `1px solid ${colour('primary-edge')}`, words: colour('primary-foreground'), corner: themed('border-top-left-radius', '--radius-control') },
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

// How a reply was ended, or that it is being stopped, as the designer draws it:
// one line in the small words, in no tile, in the element of what it is of, and
// under all else there but Resend: under his reply at its left, no wider than a
// reply reaches, or under her message at its right, its words 4 in from that
// one's edge, as a time's are. It begins with a mark at the small icon's size, in
// the line's own ink: grey, and no heavier than a time, for one that was stopped
// or is being; the warning's amber at the time limit and as the server was
// stopped; and a failure's red where the agent left. Under hers, Resend stands 8
// below it, its right edge on her tile's.
export function endedLook() {
  const { colour, themed } = window.e2e
  const problems = []
  const lines = [...document.querySelectorAll('[data-testid=reply-ended]')]
  if (!lines.length) problems.push('no line that says how a reply ended')
  const LOOKS = { stopping: ['muted-foreground', '400'], stopped: ['muted-foreground', '400'], timed_out: ['warning', '500'], server_stopped: ['warning', '500'], silent: ['destructive', '500'] }
  const step = parseFloat(themed('width', '--spacing'))
  for (const line of lines) {
    const where = `the line "${line.textContent.trim().slice(0, 40)}"`
    const near = (what, found, wanted) => {
      if (Math.abs(found - wanted) > 0.5) problems.push(`${where}, ${what}: ${found.toFixed(2)}, where the drawing gives ${wanted.toFixed(2)}`)
    }
    const message = line.closest('[data-testid=user-message], [data-testid=agent-message]')
    const [ink, weight] = LOOKS[line.dataset.state] ?? []
    const style = getComputedStyle(line)
    const mark = line.querySelector('svg')
    const found = [style.color, style.fontWeight, style.fontSize, mark && getComputedStyle(mark).color]
    const wanted = [colour(ink), weight, themed('font-size', '--text-sm'), colour(ink)]
    if (JSON.stringify(found) !== JSON.stringify(wanted)) problems.push(`${where}: ${JSON.stringify(found)}, where the drawing gives ${JSON.stringify(wanted)}`)
    if (!message || line.closest('[data-testid=message-text]') || line.hasAttribute('data-place') || line.hasAttribute('role')) problems.push(`${where} stands in no message's own element, in a tile, as a place of its own or with a role`)
    if (!message || !mark) continue
    near('its mark', mark.getBoundingClientRect().width, parseFloat(themed('width', '--spacing-icon-sm')))
    const box = line.getBoundingClientRect()
    const tile = message.querySelector('[data-testid=message-text]')
    const of = (tile.querySelector('[data-testid=reply-tile]') ?? tile).getBoundingClientRect()
    const isHers = message.matches('[data-testid=user-message]')
    const words = document.createRange()
    words.selectNodeContents(line)
    const row = message.parentElement.getBoundingClientRect()
    if (isHers) near('the right of its words, from her tile', of.right - words.getBoundingClientRect().right, step)
    else near('the left of its mark, from his tile', mark.getBoundingClientRect().left - of.left, step)
    if (box.width > (isHers ? 0.82 : 0.9) * row.width + 0.5) problems.push(`${where} is ${box.width.toFixed(1)} wide in ${row.width.toFixed(1)}`)
    for (const above of message.querySelectorAll('[data-testid=message-row], [data-testid=stamp], [data-testid=message-menu]')) if (above.getBoundingClientRect().bottom > box.top + 0.5) problems.push(`${where} stands over ${above.dataset.testid}`)
    const button = message.querySelector('[data-testid=message-failure] button')?.getBoundingClientRect()
    if (button) {
      near('the room to its button', button.top - box.bottom, 2 * step)
      near('the right of its button, from her tile', of.right - button.right, 0)
    }
  }
  return problems
}

// A message's failure that says why, as A draws it: the App's sentence under
// her tile, on her side, its right edge on her tile's, in the small words, red
// with its icon at the small icon's size before it, or in the warning's amber
// while the message waits; and its button, if any, at the right under it. One
// whose run was ended says how it was in a line of its own (endedLook).
export function failureLook() {
  const { colour, themed } = window.e2e
  const problems = []
  const failures = document.querySelectorAll('[data-testid=message-failure]:has(p)')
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

// The ring round a reply while its control has the keyboard's focus: the
// theme's ring, drawn round the reply's tiles, every one of them inside it.
export function replyRingLook(index) {
  const { colour } = window.e2e
  const reply = document.querySelectorAll('[data-testid=agent-message]')[index]
  const around = reply.querySelector('[data-testid=message-text]')
  const style = getComputedStyle(around)
  const problems = []
  if (document.activeElement !== reply.querySelector('[data-testid=message-more]')) problems.push('its control has not the focus')
  const ring = `${style.outlineWidth} ${style.outlineStyle} ${style.outlineColor}`
  if (ring !== `3px solid ${colour('ring')}`) problems.push(`its ring ${ring}`)
  const box = around.getBoundingClientRect()
  for (const tile of reply.querySelectorAll('[data-testid=reply-tile]')) {
    const drawn = tile.getBoundingClientRect()
    if (drawn.left < box.left - 0.5 || drawn.right > box.right + 0.5 || drawn.top < box.top - 0.5 || drawn.bottom > box.bottom + 0.5) problems.push(`a tile out of the ring: ${JSON.stringify([drawn.left, drawn.top, drawn.right, drawn.bottom])}`)
  }
  return problems
}
