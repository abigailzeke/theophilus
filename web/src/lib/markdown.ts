// Renders Markdown for the App: a reply, cut into the tiles it is drawn in;
// a message of the user's, whole, for the one tile it is; and a document of
// the conversation, whole, for the reader. A reply and a document may have
// been written at the instruction of a page the agent read, and a message
// may hold what the user pasted from one, so all three are treated as
// hostile, by one set of rules (withRules()):
// - HTML is off, so no tag of their own reaches the page;
// - only http, https and mailto links are links. Each opens in a new tab
//   with no opener and no referrer;
// - an image is never loaded, and is shown as its link;
// - no element gets a style or an event handler, so nothing in them can
//   run, load, or draw over the App's own controls;
// - a link leads to one address, whatever its words hold, and is followed by
//   that address's host unless its words are the address and begin with it;
//   the host is drawn in its own direction, whatever stands round it, and in
//   a block that holds a link a mark of direction is only text, as HTML is:
//   it is shown, as its code point, and turns nothing.
// With HTML off, markdown-it sets a style only for a table column's
// alignment, which is turned into a class here, and never sets a handler.
//
// A document is one file, with nothing beside it, so it has rules of its
// own for what it points at within itself and beside itself
// (documentHtml()), which change nothing of the rules above:
// - a relative link is drawn as its words, and is no link;
// - a link to a heading of the same document is a link within the page,
//   which DocumentText follows to the heading, and one to a heading the
//   document lacks is drawn as its words;
// - a relative picture is drawn as a reply draws a picture it does not
//   load, "Image: " and its alternative text, and is no link.
//
// It also writes the line by which a message quotes a question, whose words are
// plain text (quotationOf()), and has that line drawn, and read for whoever names
// the message by it (firstLine()), as the question was asked.

import markdownIt, { type Env, type MarkdownIt, type StateBlock, type Token } from 'markdown-it'
import { codePoint, isHidden } from './visible'

// An http or https address without its two slashes is read by a browser as a
// place on the App's own host.
const LINK = /^(https?:\/\/|mailto:)/i

// markdown-it's helpers, the same for every instance.
const { utils } = markdownIt()
const escape = utils.escapeHtml

// Percent-decoding as decodeURIComponent does it, except that a sequence
// that is not UTF-8 becomes U+FFFD instead of throwing. markdown-it keeps
// such a sequence in a link's href.
const { decode } = utils.lib.mdurl
const decodeComponent = (text: string) => decode(text, decode.componentChars)

// A token's attribute as a string, or '' if absent.
function attr(token: Token, name: string): string {
  const value = token.attrGet(name)
  return value === null ? '' : String(value)
}

// Normalises an address for comparison with a link's text: trimmed,
// without scheme or trailing slashes, and lower-cased. The caller decodes
// the href first, with normalizeLinkText.
function asWords(address: string): string {
  return address
    .trim()
    .replace(/^(https?:\/\/|mailto:)/i, '')
    .replace(/\/+$/, '')
    .toLowerCase()
}

// A link's destination in brief: the host a browser would read, or everyone
// a mailto link writes to, a character of theirs that shows nothing given as
// its code point; or '' where there is none, which is an address of no link.
function whereTo(address: string): string {
  const href = address.trim()
  if (!LINK.test(href)) return ''
  if (/^mailto:/i.test(href)) {
    const [, first, fields] = /^([^?]*)\??(.*)$/s.exec(href.slice(7))!
    const named = fields.split('&').map((field) => /^([^=]*)=?(.*)$/s.exec(field)!).filter(([, name]) => /^(?:to|b?cc)$/i.test(decodeComponent(name)))
    const everyone = [first, ...named.map(([, , to]) => to)].map((to) => decodeComponent(to).trim()).filter(Boolean)
    return [...everyone.join(', ')].map((character) => (isHidden(character) ? codePoint(character.codePointAt(0)!) : character)).join('')
  }
  try {
    return new URL(href).hostname
  } catch {
    return ''
  }
}

// Whether words that are an address begin with where it leads, so that who
// reads them reads that first.
function beginsWith(words: string, to: string): boolean {
  const said = asWords(words)
  return said.startsWith(to.toLowerCase()) && /^(?:[/?#:]|$)/.test(said.slice(to.length))
}

// Where a link leads, drawn after it: the two stand in one box, and the
// words, a link's own `dir`, and the host each in one inside it, so that no
// words that read from right to left, the link's own or those round it, turn
// the host or put it before its link.
const TOGETHER = '<bdi dir="ltr">'
const leadsTo = (to: string) => `<bdi dir="ltr" data-testid="link-to" class="text-sm text-muted-foreground"> (${escape(to)})</bdi></bdi>`

// What a link's token is told: that it stands `within` another link, and is
// only words there, or that it is drawn as its words alone; that its words
// are its `own` address, typed by itself; and, at its close, where it leads,
// if that is to be shown.
interface Told {
  within?: boolean
  own?: boolean
  to?: string
}
const told = (token: Token): Told => (token.meta ?? {}) as Told

// Where the link_close stands that closes the link_open at `index`.
function closing(tokens: Token[], index: number): number {
  let at = index
  for (let depth = 1; depth; ) if (/^link_(?:open|close)$/.test(tokens[(at += 1)].type)) depth += tokens[at].nesting
  return at
}

// The words of the link from `index` to its close at `end`, each link and
// picture among them told that it stands within one.
function wordsWithin(tokens: Token[], index: number, end: number): string {
  let words = ''
  for (const token of tokens.slice(index + 1, end)) {
    if (/^(?:link_open|link_close|image)$/.test(token.type)) token.meta = { ...told(token), within: true }
    if (token.type === 'image') words += 'Image: '
    if (token.type === 'text' || token.type === 'code_inline') words += token.content
  }
  return words
}

// Unicode's marks of direction, which show nothing. One in a link's words can
// close the boxes that hold them and their host, and one before the link can
// turn the line it is broken over: either puts words of the writer's own where
// the host is looked for.
const DIRECTION = /\p{Bidi_Control}/gu

// A markdown-it with the App's rules, which takes as an address what
// `validate` takes, and names the box each table scrolls in `table`, its
// handle.
function withRules(validate: (url: string) => boolean, table: string): MarkdownIt {
  const md = markdownIt({ html: false, linkify: true, typographer: false })
  md.linkify.set({ fuzzyLink: false, fuzzyEmail: false, fuzzyIP: false })
  md.validateLink = validate

  md.renderer.rules.link_open = (tokens, index, options, _env, self) => {
    const token = tokens[index]
    if (told(token).within) return ''
    const href = attr(token, 'href')
    const to = whereTo(href)
    if (!to) token.attrs = (token.attrs ?? []).filter(([name]) => name !== 'href')
    token.attrSet('target', '_blank')
    token.attrSet('rel', 'noopener noreferrer')
    token.attrSet('dir', 'auto')
    // If a link's text is not its address, its destination is shown after
    // it, so it is visible before the link is pressed.
    const end = closing(tokens, index)
    const words = wordsWithin(tokens, index, end)
    const itself = (told(token).own || asWords(words) === asWords(md.normalizeLinkText(href))) && beginsWith(words, to)
    if (!to || itself) return self.renderToken(tokens, index, options)
    tokens[end].meta = { to }
    return `${TOGETHER}${self.renderToken(tokens, index, options)}`
  }

  md.renderer.rules.link_close = (tokens, index, options, _env, self) => {
    const { within, to } = told(tokens[index])
    return within ? '' : `${self.renderToken(tokens, index, options)}${to ? leadsTo(to) : ''}`
  }

  md.renderer.rules.image = (tokens, index, options, env, self) => {
    const token = tokens[index]
    const src = attr(token, 'src')
    const alt = token.children ? self.renderInlineAsText(token.children, options, env) : token.content
    const label = escape(`Image: ${alt || src || 'no address'}`)
    const to = told(token).within ? '' : whereTo(src)
    if (!to) return `<span class="italic">${label}</span>`
    const link = `<a href="${escape(src)}" target="_blank" rel="noopener noreferrer" dir="auto" class="italic">${label}</a>`
    return asWords(alt || src) === asWords(src) && beginsWith(src, to) ? link : `${TOGETHER}${link}${leadsTo(to)}`
  }

  // A block's words, where they hold a link, with each mark of direction as
  // its code point, whatever holds it: words, code or a picture's own.
  const { renderer } = md
  const inline = renderer.renderInline.bind(renderer)
  renderer.renderInline = (...block) => {
    const html = inline(...block)
    return html.includes('<a ') ? html.replace(DIRECTION, (mark) => codePoint(mark.codePointAt(0)!)) : html
  }

  // A table scrolls inside its own box, so the page never has to, its words
  // kept whole in their cells.
  md.renderer.rules.table_open = () => `<div data-testid="${table}" class="max-w-full overflow-x-auto wrap-normal"><table>\n`
  md.renderer.rules.table_close = () => '</table></div>\n'

  // A column's alignment becomes a utility instead of markdown-it's inline
  // style, which the page's Content Security Policy refuses.
  for (const rule of ['th_open', 'td_open'] as const) {
    md.renderer.rules[rule] = (tokens, index, options, _env, self) => {
      const token = tokens[index]
      const style = attr(token, 'style')
      if (style) {
        const align = /text-align:\s*(left|center|right)/.exec(style)?.[1]
        token.attrs = (token.attrs ?? []).filter(([name]) => name !== 'style')
        if (align) token.attrJoin('class', ALIGN[align])
      }
      return self.renderToken(tokens, index, options)
    }
  }
  return md
}

const ALIGN: Record<string, string> = { left: 'text-left', center: 'text-center', right: 'text-right' }

// Markdown with a messenger's formatting, for a reply and for a message of
// the user's: an address is a link's only where it is an http, https or
// mailto one, and there is no heading and no rule. A heading of any level is
// a paragraph in bold, and a rule is nothing. In a list written with no
// blank line between its items, markdown-it hides an item's paragraphs and
// draws their words bare: here they stand in a box, so that every block is
// an element, two that a rule stood between never run together, and the
// room between any two is the same with a rule as without, for whoever draws
// them to give (lib/tiles.ts). A document keeps its headings, its rules and
// its bare words.
function messenger(): MarkdownIt {
  const md = withRules((url) => whereTo(url) !== '', 'reply-table')
  md.renderer.rules.paragraph_open = (tokens, index) => (tokens[index].hidden ? '<div>' : '<p>')
  md.renderer.rules.paragraph_close = (tokens, index) => (tokens[index].hidden ? '</div>\n' : '</p>\n')
  md.renderer.rules.heading_open = () => '<p><strong>'
  md.renderer.rules.heading_close = () => '</strong></p>\n'
  md.renderer.rules.hr = () => ''
  return md
}

const md = messenger()

// A reply cut into the tiles it is drawn in, as an instant messenger draws
// a run of messages, each tile as its HTML. The cut is at the reply's
// top-level blocks:
// - a paragraph begins a tile;
// - a heading begins a tile, and keeps the block after it, a heading too,
//   so that no heading stands alone; a heading at the end of a reply that
//   is whole joins the tile before it, unless a rule cut the two apart,
//   since a rule's cut is never undone; at the end of a reply still
//   arriving, where the stream has made a heading sure before its block, it
//   begins the tile its block will join, so that it never moves from one
//   tile to the next;
// - a rule cuts, and is not drawn: the gap between two tiles is the break;
// - any other block, a list, a code block, a table or a quotation, stays
//   whole in the tile before it, and begins a tile where nothing stands
//   before it, as at the reply's start or after a rule;
// - a link's definition, such as [1]: https://example.com, draws nothing
//   and is no block, but for a whole reply that holds nothing else to draw,
//   which is one tile of its lines as they were written.
// While the reply is arriving, and not yet `whole`, only what sureSoFar()
// keeps of it is cut, its first `sure` characters at the least, so that no
// tile drawn is ever taken away.
export function replyTiles(text: string, whole = false, sure = 0): string[] {
  const env: Env = {}
  const tokens = md.parse(whole ? text : sureSoFar(text, sure), env)
  const tiles: Token[][] = []
  // Whether the last tile takes the block that comes next, whether it
  // holds headings alone so far, and whether a rule cut it from the tile
  // before it.
  let open = false
  let headed = false
  let ruled = false
  for (const block of blocks(tokens)) {
    const type = block[0].type
    if (type === 'hr') {
      open = false
      headed = false
      continue
    }
    const heading = type === 'heading_open'
    if (!open || (!headed && (heading || type === 'paragraph_open'))) {
      ruled = !open && tiles.length > 0
      tiles.push([])
    }
    tiles[tiles.length - 1].push(...block)
    open = true
    headed = heading
  }
  if (whole && !tiles.length && env.references) return [text.trim().split(/\n\s*/).map((line) => `<p>${md.renderInline(line)}</p>\n`).join('')]
  if (whole && headed && !ruled && tiles.length > 1) tiles[tiles.length - 2].push(...tiles.pop()!)
  return tiles.map((tile) => md.renderer.render(tile, md.options, env))
}

// The part of a reply still arriving whose every block is sure of its kind
// and of its tile, so that what is drawn of it is never taken back: whole
// lines alone; less its last paragraph until a blank line ends it, since a
// line after it may yet make it a table's head or a heading, or prove it a
// list's number or a fence's first marks; and less the headings at its
// end, which wait for the block they keep. Its first `sure` characters are
// kept whatever follows them, as the stream has made them sure.
export function sureSoFar(text: string, sure = 0): string {
  const lined = text.slice(0, text.lastIndexOf('\n') + 1)
  const lines = lined.split('\n').length - 1
  const top = blocks(md.parse(lined, {}))
  let keep = top.length
  if (keep && top[keep - 1][0].type === 'paragraph_open' && top[keep - 1][0].map![1] === lines) keep -= 1
  while (keep && top[keep - 1][0].type === 'heading_open') keep -= 1
  const kept = keep === top.length ? lined : lined.split('\n').slice(0, top[keep][0].map![0]).map((line) => `${line}\n`).join('')
  return kept.length < sure ? text.slice(0, sure) : kept
}

// The reply's top-level blocks, each as its tokens.
function blocks(tokens: Token[]): Token[][] {
  const found: Token[][] = []
  for (let start = 0; start < tokens.length; ) {
    const end = blockEnd(tokens, start)
    found.push(tokens.slice(start, end))
    start = end
  }
  return found
}

// The index just past the top-level block that begins at `start`: its own
// token, or the token that closes it.
function blockEnd(tokens: Token[], start: number): number {
  if (tokens[start].nesting !== 1) return start + 1
  let end = start + 1
  while (!(tokens[end].level === tokens[start].level && tokens[end].nesting === -1)) end += 1
  return end + 1
}

// A message of the user's, whose marks mean what a reply's do, read by the
// line (byLine()), and with nothing the user typed lost by it: a mark is
// drawn as what it does, and every other character as itself, in its place.
// So what a reply draws as nothing, or at the cost of words, is no mark
// here, and stands as it was typed: a rule, the line under words that makes
// them a heading, a table, whose rows lose what is past its head, and a
// link's definition.
const typed = byLine(messenger().disable(['table', 'hr', 'lheading', 'reference']))

// A reply is written in a document's grammar, where a line with no mark of
// its own goes on with the block above it. A message is typed in a
// messenger, where a line break ends the line it is put after: so each line
// is read by the mark it begins with, by markdown-it's own rule for that
// mark, given only the lines that are the mark's:
// - a quotation is the lines that begin with > and a space, to the last that
//   has words, and no > without the space quotes anything;
// - a list is the lines that begin with a list's mark, and the blank ones
//   between them; a line with a number is an item under words too, whatever
//   the number;
// - a fence is one only where another closes it;
// - four spaces are code's only at the start or under a blank line, and
//   under words they are spaces.
function byLine(md: MarkdownIt): MarkdownIt {
  const { ruler } = md.block
  const [code, fence, blockquote, list] = ['code', 'fence', 'blockquote', 'list'].map((name) => markdownIt('zero').enable(name).block.ruler.getRules('')[0])
  ruler.at('code', (state, line, end, silent) => (state.isEmpty(line - 1) || !WORDS_END.test(state.tokens.at(-1)?.type ?? '')) && code(state, line, end, silent))
  ruler.at('fence', (state, line, end, silent) => (silent || closes(state, line, end)) && fence(state, line, end, silent), { alt: ['paragraph', 'blockquote', 'list'] })
  ruler.at('blockquote', (state, line, end, silent) => {
    const past = runEnd('quotation', state, line, end)
    return past > line && blockquote(state, line, past, silent)
  }, { alt: ['paragraph', 'blockquote', 'list'] })
  ruler.at('list', (state, line, end, silent) => {
    if (silent) return LISTED.test(lineOf(state, line)) && state.sCount[line] - state.blkIndent < 4
    const past = runEnd('list', state, line, end)
    return past > line && list(state, line, past, silent)
  }, { alt: ['paragraph', 'blockquote'] })
  return md
}
// A list's mark, for each pattern that looks for one.
const LIST_MARK = String.raw`(?:[*+-]|\d{1,9}[.)])`
const LISTED = new RegExp(`^${LIST_MARK}[ \\t]+[^ \\t]`)
const WORDS_END = /^(?:paragraph|blockquote|bullet_list|ordered_list)_close$/

// A line as a block's rule sees it, less the marks of what it stands in and
// the spaces before its first word.
function lineOf(state: StateBlock, line: number): string {
  return state.src.slice(state.bMarks[line] + state.tShift[line], state.eMarks[line])
}

// What a block asks of the lines after its own is read once for all that ask
// it from inside the same block, and kept by what is asked, how deep, and
// where that block ends: so a message is read in time that grows in step with
// its length, however many marks it holds.
function readOnce<T>(state: StateBlock, what: string, end: number, read: () => T, holds: (kept: T) => boolean = () => true): T {
  const kept = (state.env.kept ??= new Map<string, unknown>()) as Map<string, T>
  const key = `${what} ${state.level} ${end}`
  const found = kept.get(key)
  if (found !== undefined && holds(found)) return found
  const now = read()
  kept.set(key, now)
  return now
}

// What makes a line of a message a quotation, for whoever reads one and for
// whoever writes one: a > and a space, after any spaces of its own.
const QUOTED = /^[ \t]*> /
export const isQuoted = (line: string): boolean => QUOTED.test(line)

// The lines that a mark's run goes on through, each as lineOf() gives it, and
// those of them it may end with.
const RUNS = {
  quotation: { through: QUOTED, last: /[^> \t]/ },
  list: { through: new RegExp(`^${LIST_MARK}(?:[ \\t]|$)|^$`), last: /./ },
}

// The line past the end of the run that `line` is in, before `end`, or no line
// past `line` where it is in none.
function runEnd(mark: keyof typeof RUNS, state: StateBlock, line: number, end: number): number {
  const { through, last } = RUNS[mark]
  const run = readOnce(state, mark, end, () => {
    let past = line
    let next = line
    for (; next < end && through.test(lineOf(state, next)); next += 1) if (last.test(lineOf(state, next))) past = next + 1
    return { from: line, next, past }
  }, ({ from, next }) => from <= line && line < next)
  return run.past
}

// Whether a fence that begins at `line` has one to close it before `end`. Of
// the lines that could close one, read from the last up, only those longer
// than every one after them are kept: the first as long as the fence is then
// the last there is.
function closes(state: StateBlock, line: number, end: number): boolean {
  const opens = /^(?:`{3,}|~{3,})/.exec(lineOf(state, line))?.[0]
  if (!opens) return false
  const closing = readOnce(state, 'fence', end, () => {
    const found: Record<string, Array<{ at: number; length: number }>> = { '`': [], '~': [] }
    for (let at = end - 1; at > line; at -= 1) {
      const marks = /^(?:`{3,}|~{3,})(?=[ \t]*$)/.exec(lineOf(state, at))?.[0]
      if (marks && state.sCount[at] - state.blkIndent < 4 && marks.length > (found[marks[0]].at(-1)?.length ?? 0)) found[marks[0]].push({ at, length: marks.length })
    }
    return found
  })
  return (closing[opens[0]].find(({ length }) => length >= opens.length)?.at ?? 0) > line
}

// An address typed by itself keeps its spelling, and is a link whose text
// is its address.
typed.normalizeLinkText = (address) => address
const linked = typed.renderer.rules.link_open!
typed.renderer.rules.link_open = (tokens, index, ...rest) => {
  if (tokens[index].info === 'auto') tokens[index].meta = { ...told(tokens[index]), own: true }
  return linked(tokens, index, ...rest)
}

// A line of marks with no words, such as a > or a - alone, marks nothing.
const MARKS_ALONE = new RegExp(`^(?:(?:[>#]|${LIST_MARK})[ \\t]*)+$`)
typed.block.ruler.before('blockquote', 'marks_alone', (state, line, _end, silent) => {
  const words = lineOf(state, line)
  if (silent || !MARKS_ALONE.test(words)) return false
  state.line = line + 1
  state.push('paragraph_open', 'p', 1).map = [line, state.line]
  Object.assign(state.push('inline', '', 0), { content: words, map: [line, state.line], children: [] })
  state.push('paragraph_close', 'p', -1)
  return true
})

// A * inside a word or a sum is no mark, as a _ there is none in a reply too.
typed.inline.State = class extends typed.inline.State {
  scanDelims(start: number, canSplitWord: boolean) {
    return super.scanDelims(start, canSplitWord && this.src[start] !== '*')
  }
}

// A link with no words to press, or one that leads nowhere, as in list[0](),
// is no link, and a picture that leads nowhere is none.
const NO_LINK = /^\[\s*\]|\(\s*\)$/
for (const name of ['link', 'image']) {
  const rule = markdownIt('zero').enable(name).inline.ruler.getRules('').at(-1)!
  typed.inline.ruler.at(name, (state, silent) => {
    const start = state.pos
    if (!rule(state, true)) return false
    const none = NO_LINK.test(state.src.slice(start, state.pos))
    if (silent && !none) return true
    state.pos = start
    return !none && rule(state, false)
  })
}

// What the blocks of a message leave out, put back before their words are
// read:
// - the blank lines between two blocks are a box of as many line breaks,
//   which stands in an item, at its end, where they part two items;
// - an ordered list's item keeps the number it was given, as it was typed:
//   the browser counts them, and where it would draw one of a list
//   otherwise, each of that list is given its own (the theme's
//   typed-number), since no two browsers set theirs in the same place; and
//   one of more than two digits takes the room of the rest (ROOM), without
//   which its first ones would stand outside the tile;
// - the words after a fence are the first line of its code, and two fences
//   with nothing between them are no code, and stand as they were typed;
// - a paragraph keeps the spaces it begins with.
// A line break is no mark either, and the rules that read the words would
// make a space of it, or drop what stands round it: so it goes through them
// as BREAK, which they take for a space like any other and never write.
const ROOM = ['ml-[1ch]', 'ml-[2ch]', 'ml-[3ch]', 'ml-[4ch]', 'ml-[5ch]', 'ml-[6ch]', 'ml-[7ch]']
const BLANK = /^[ \t>]*$/
const BREAK = '\v'
typed.core.ruler.after('block', 'left_out', (state) => {
  const lines = state.src.split('\n')
  const tokens: Token[] = []
  // A paragraph of `words`, or, `hidden`, their box (messenger()).
  const paragraph = (words: string, hidden = false) => {
    const inline = Object.assign(new state.Token('inline', '', 0), { content: words, children: [] })
    return [new state.Token('paragraph_open', 'p', 1), inline, new state.Token('paragraph_close', 'p', -1)].map((token) => Object.assign(token, { hidden }))
  }
  // Of each numbered list that is open, its items, the number the browser
  // gives the next, and whether it has drawn each as it was typed so far.
  const open: Array<{ items: Token[]; next: number; counted: boolean }> = []
  let line = 0
  for (const token of state.tokens) {
    if (token.map) {
      const blank = lines.slice(line, token.map[0]).filter((each) => BLANK.test(each)).length
      if (blank) tokens.splice(token.type === 'list_item_open' ? -1 : tokens.length, 0, ...paragraph('\n'.repeat(blank), true))
      line = token.map[token.nesting ? 0 : 1]
    }
    if (token.type === 'ordered_list_open') open.push({ items: [], next: Number(token.attrGet('start') ?? 1), counted: true })
    if (token.type === 'list_item_open' && token.info) {
      const list = open.at(-1)!
      list.items.push(token)
      list.counted &&= `${token.info}${token.markup}` === `${list.next}.`
      list.next += 1
      if (token.info.length > 2) token.attrJoin('class', ROOM[token.info.length - 3])
    }
    if (token.type === 'ordered_list_close') {
      const { items, counted } = open.pop()!
      if (!counted) for (const item of items) {
        item.attrJoin('class', 'typed-number')
        item.attrSet('data-number', `${item.info}${item.markup}`)
      }
    }
    if (token.type === 'fence' && !`${token.info}${token.content}`.trim()) {
      for (const each of [token.markup, ...token.content.split('\n').slice(1), token.markup]) tokens.push(...paragraph(each || '\n', !each))
      continue
    }
    if (token.type === 'fence' && token.info.trim()) {
      token.content = `${token.info.trim()}\n${token.content}`
      token.info = ''
    }
    if (token.type === 'inline' && token.level === 1 && tokens.at(-1)?.type === 'paragraph_open') token.content = lines.slice(...token.map!).join('\n')
    tokens.push(token)
  }
  for (const token of tokens) if (token.type === 'inline') token.content = token.content.replaceAll('\n', BREAK)
  state.tokens = tokens
})

// And once they are read: each line break as itself; what a reply draws
// decoded, an escaped mark or a character's name, as it was typed; and so the
// marks of bold, italics or a line through with no words between them, as in
// *_* or *.*, words being a letter, a number, an emoji, code, a link or a
// picture.
const PAIRED = /^(?:strong|em|s)_/
const WORDS = /[\p{L}\p{N}\p{Extended_Pictographic}]/u
typed.core.ruler.before('text_join', 'as_typed', (state) => asTyped(state.tokens))
function asTyped(tokens: Token[]): void {
  const open: Array<{ token: Token; before: number }> = []
  let words = 0
  for (const token of tokens) {
    if (token.type === 'text_special') token.content = token.markup
    token.content = token.content.replaceAll(BREAK, '\n')
    if (token.children) asTyped(token.children)
    if (/^(?:code_inline|link_open|image)$/.test(token.type) || WORDS.test(token.content)) words += 1
    if (!PAIRED.test(token.type)) continue
    if (token.nesting === 1) open.push({ token, before: words })
    else {
      const { token: opening, before } = open.pop()!
      if (before === words) for (const mark of [opening, token]) Object.assign(mark, { type: 'text', nesting: 0, content: mark.markup })
    }
  }
}

// A question that a message quotes stands in it as a line that begins with > and
// a space (lib/quoted.ts). Its words are plain text and the message is Markdown,
// so what would be a mark in them is escaped as it is put there, by
// quotationOf(), and the line is read back by the exact inverse of that: one
// that is, letter for letter, what quotationOf() writes of a question is that
// question, and is drawn as its words, in which no mark is read. Every other
// line that is quoted is a quotation like any, whose marks are read and whose
// backslashes stand (as_typed), so that nothing typed by hand is taken
// for an escape but a line in which each mark has one.
//
// Of a question's words only an http or https address is read, found as any in
// a message is: it is a link by the rules there are, and is written as it is,
// since an escape in it would cut it short. One that holds a backslash is none.
const asked = markdownIt('zero', { linkify: true }).enable('linkify')
asked.linkify = typed.linkify
asked.normalizeLinkText = typed.normalizeLinkText
asked.normalizeLink = (address) => (address.includes('\\') ? '' : typed.normalizeLink(address))
asked.validateLink = (address) => /^https?:/i.test(address) && whereTo(address) !== ''
const partsOf = (question: string): Token[] => asked.parseInline(question, {})[0].children ?? []

// The marks of a question's words: each of these wherever it stands, but a * or
// a _, or several of one, between two letters or numbers, where they are none
// (scanDelims()); and what would begin a heading, a quotation or a list at the
// question's start, whose last character is the one that is escaped.
const MARK = /[\p{L}\p{N}]([*_])\1*(?=[\p{L}\p{N}])|[\\`~[<*_]/gu
const BEGINS = /^(?:#{1,6}|[>+-]|\d{1,9}[.)])(?=[ \t]|$)/
const ESCAPED = /\\([\\`~[<*_#>+.)-])/g

// The line that quotes a question.
export function quotationOf(question: string): string {
  const words = partsOf(question).map(({ level, content }) => (level ? content : content.replace(MARK, (mark) => (mark.length > 1 ? mark : `\\${mark}`))))
  return `> ${words.join('').replace(BEGINS, (mark) => `${mark.slice(0, -1)}\\${mark.slice(-1)}`)}`
}

// The question that a line quotes, by the line and the one under it; or null
// where it is no such line, or the first of a longer quotation. A question has
// no space round it.
function questionIn(line: string, next: string): string | null {
  if (!isQuoted(line) || isQuoted(next)) return null
  const question = line.slice(2).replace(ESCAPED, '$1')
  return question && !/^[ \t]|[ \t]$/.test(question) && quotationOf(question) === line ? question : null
}

typed.block.ruler.before('marks_alone', 'question', (state, line, end, silent) => {
  if (silent || state.level) return false
  const [own, next] = [line, line + 1].map((each) => (each < end ? state.src.slice(state.bMarks[each], state.eMarks[each]) : ''))
  const question = questionIn(own, next)
  if (question === null) return false
  state.line = line + 1
  const map: [number, number] = [line, state.line]
  state.push('blockquote_open', 'blockquote', 1).map = map
  state.push('paragraph_open', 'p', 1).map = map
  Object.assign(state.push('question', '', 0), { content: question, map })
  state.push('paragraph_close', 'p', -1)
  state.push('blockquote_close', 'blockquote', -1)
  return true
})
typed.renderer.rules.question = (tokens, index, options, env, self) => self.renderInline(partsOf(tokens[index].content), options, env)

// A message's first line as plain text, for whoever names the message by it: one
// that quotes a question has that question's words, and any other is as it is.
export function firstLine(text: string): string {
  const [line, next = ''] = text.split('\n', 2)
  const question = questionIn(line, next)
  return question === null ? line : `> ${question}`
}

// A message of the user's as the HTML of its one tile, its line breaks in
// its text for whoever draws it to keep (UserText.vue).
export const messageHtml = (text: string): string => typed.render(text)

// What a document's address points at: `absolute`, an address with a
// scheme or a host of its own, or none, which the reply's rules decide;
// `heading`, a place in the document itself, after a #; or `relative`, a
// file beside the document, which a document of one file does not have.
type Pointing = 'absolute' | 'heading' | 'relative'
const SCHEME = /^[a-z][a-z0-9+.-]*:/i
function pointing(address: string): Pointing {
  const given = address.trim()
  if (!given || SCHEME.test(given) || given.startsWith('//')) return 'absolute'
  return given.startsWith('#') ? 'heading' : 'relative'
}

// The id a document's heading is given in the page, so that no heading of
// a document can take an id of the App's own.
export const HEADING_ID = 'heading-'

// A heading's name in the document, as GitHub makes it from the heading's
// words: lower-cased, with no character but a letter, a mark, a number, a
// connector, a hyphen or a space, and each space a hyphen.
export function slugOf(words: string): string {
  return words
    .toLowerCase()
    .replace(/[^\p{L}\p{M}\p{N}\p{Pc} -]/gu, '')
    .replace(/ /g, '-')
}

// The words of a heading's inline tokens, its code and its pictures'
// alternative text among them.
function wordsOf(tokens: Token[] | null): string {
  return (tokens ?? []).map((token) => (token.type === 'text' || token.type === 'code_inline' ? token.content : token.type === 'image' ? wordsOf(token.children) : '')).join('')
}

// The ids of a document's headings by their names, as documentHtml()
// keeps them in its env.
const headingsOf = (env: Env | undefined): Map<string, string> => (env?.headings instanceof Map ? env.headings : new Map())

// A document's Markdown: an address is a link's where a reply's would be,
// and also where it points at a place in the document or beside it, for
// the reader's own rules to decide.
const doc = withRules((url) => whereTo(url) !== '' || pointing(url) !== 'absolute', 'document-table')
const replied = doc.renderer.rules.link_open!

// The heading a link points at, as the id it has in the page, or null.
function headingOf(href: string, env: Env | undefined): string | null {
  return headingsOf(env).get(decodeComponent(href.trim().slice(1)).toLowerCase()) ?? null
}

doc.renderer.rules.link_open = (tokens, index, options, env, self) => {
  const token = tokens[index]
  const href = attr(token, 'href')
  const kind = pointing(href)
  if (told(token).within || kind === 'absolute') return replied(tokens, index, options, env, self)
  const heading = kind === 'heading' ? headingOf(href, env) : null
  const end = closing(tokens, index)
  if (heading === null) {
    // Drawn as its words: the link's own tags are left out.
    tokens[end].meta = { within: true }
    return ''
  }
  wordsWithin(tokens, index, end)
  token.attrs = [['href', `#${heading}`]]
  return self.renderToken(tokens, index, options)
}

// A picture, relative or remote, is drawn by the reply's own rule: a link
// for a remote one, and the words of one it does not load for any other.

// A whole document's HTML: each heading given an id from its name, the
// first of a name as it is and each after it with -1, -2 and on, as GitHub
// numbers them, and the focus it takes when a link brings the user to it.
// The number a name takes next is kept, so that a name repeated costs no
// more than one said once: each count goes on from the last its name took,
// past any id a heading of its own has taken.
export function documentHtml(text: string): string {
  const headings = new Map<string, string>()
  const next = new Map<string, number>()
  const env: Env = { headings }
  const tokens = doc.parse(text, env)
  tokens.forEach((token, index) => {
    if (token.type !== 'heading_open') return
    const slug = slugOf(wordsOf(tokens[index + 1]?.children ?? null))
    if (!slug) return
    let count = next.get(slug) ?? 0
    let name = count ? `${slug}-${count}` : slug
    while (headings.has(name)) name = `${slug}-${(count += 1)}`
    next.set(slug, count + 1)
    headings.set(name, `${HEADING_ID}${name}`)
    token.attrSet('id', `${HEADING_ID}${name}`)
    token.attrSet('tabindex', '-1')
  })
  return doc.renderer.render(tokens, doc.options, env)
}
