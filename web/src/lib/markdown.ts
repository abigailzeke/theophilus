// Renders Markdown for the App: a reply, cut into the tiles it is drawn in,
// and a document of the conversation, whole, for the reader. Both may have
// been written at the instruction of a page the agent read, so both are
// treated as hostile, by one set of rules (withRules()):
// - HTML is off, so no tag of their own reaches the page;
// - only http, https and mailto links are links. Each opens in a new tab
//   with no opener and no referrer;
// - an image is never loaded, and is shown as its link;
// - no element gets a style or an event handler, so nothing in them can
//   run, load, or draw over the App's own controls;
// - a link whose text is not its address is followed by its destination.
// With HTML off, markdown-it sets a style only for a table column's
// alignment, which is turned into a class here, and never sets a handler.
//
// A document is one file, with nothing beside it, so the reader adds rules
// of its own for what a document points at within itself and beside
// itself (documentHtml()), and changes nothing of the rules above:
// - a relative link is drawn as its words, and is no link;
// - a link to a heading of the same document is a link within the page,
//   which the reader follows to the heading, and one to a heading the
//   document lacks is drawn as its words;
// - a relative picture is drawn as a reply draws a picture it does not
//   load, "Image: " and its alternative text, and is no link.

import markdownIt, { type Env, type MarkdownIt, type Token } from 'markdown-it'

const LINK = /^(https?:|mailto:)/i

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

// A link's destination in brief: the host a browser would read, or a
// mailto link's address.
function whereTo(href: string): string {
  if (/^mailto:/i.test(href)) return decodeComponent(href.slice(7).split('?')[0]).trim()
  try {
    return new URL(href).hostname
  } catch {
    return ''
  }
}

// A markdown-it with the App's rules, which takes as an address what
// `validate` takes, and names the box each table scrolls in `table`, its
// handle.
function withRules(validate: (url: string) => boolean, table: string): MarkdownIt {
  const md = markdownIt({ html: false, linkify: true, typographer: false })
  md.linkify.set({ fuzzyLink: false, fuzzyEmail: false, fuzzyIP: false })
  md.validateLink = validate

  md.renderer.rules.link_open = (tokens, index, options, _env, self) => {
    const token = tokens[index]
    const href = attr(token, 'href')
    if (!LINK.test(href.trim())) token.attrs = (token.attrs ?? []).filter(([name]) => name !== 'href')
    token.attrSet('target', '_blank')
    token.attrSet('rel', 'noopener noreferrer')
    // If a link's text is not its address, its destination is shown after
    // it, so it is visible before the link is pressed.
    let words = ''
    let depth = 0
    for (let next = index + 1; next < tokens.length; next += 1) {
      const inside = tokens[next]
      if (inside.type === 'link_open') depth += 1
      else if (inside.type === 'link_close') {
        if (depth === 0) {
          const to = LINK.test(href.trim()) ? whereTo(href) : ''
          if (to && asWords(words) !== asWords(md.normalizeLinkText(href))) inside.meta = { to }
          break
        }
        depth -= 1
      } else if (inside.type === 'text' || inside.type === 'code_inline') words += inside.content
    }
    return self.renderToken(tokens, index, options)
  }

  md.renderer.rules.link_close = (tokens, index, options, _env, self) => {
    const to = (tokens[index].meta as { to?: string } | null)?.to
    return `${self.renderToken(tokens, index, options)}${to ? `<span data-testid="link-to" class="text-sm text-muted-foreground"> (${escape(to)})</span>` : ''}`
  }

  md.renderer.rules.image = (tokens, index, options, env, self) => {
    const token = tokens[index]
    const src = attr(token, 'src')
    const alt = token.children ? self.renderInlineAsText(token.children, options, env) : token.content
    const label = escape(`Image: ${alt || src || 'no address'}`)
    if (src && LINK.test(src.trim())) {
      return `<a href="${escape(src)}" target="_blank" rel="noopener noreferrer" class="italic">${label}</a>`
    }
    return `<span class="italic">${label}</span>`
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

// A reply's Markdown: an address is a link's only where it is an http,
// https or mailto one.
const md = withRules((url) => LINK.test(url.trim()), 'reply-table')

// A reply is drawn with a messenger's formatting, which has no heading and
// no rule: a heading of any level is a paragraph in bold, and a rule is
// nothing. In a list written with no blank line between its items,
// markdown-it hides an item's paragraphs and draws their words bare: here
// they stand in a box, so that every block of a reply is an element, two
// that a rule stood between never run together, and the room between any
// two is the same with a rule as without, for whoever draws them to give
// (ReplyText.vue). A document keeps its headings, its rules and its bare
// words.
md.renderer.rules.paragraph_open = (tokens, index) => (tokens[index].hidden ? '<div>' : '<p>')
md.renderer.rules.paragraph_close = (tokens, index) => (tokens[index].hidden ? '</div>\n' : '</p>\n')
md.renderer.rules.heading_open = () => '<p><strong>'
md.renderer.rules.heading_close = () => '</strong></p>\n'
md.renderer.rules.hr = () => ''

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
const doc = withRules((url) => LINK.test(url.trim()) || pointing(url) !== 'absolute', 'document-table')
const replied = {
  link_open: doc.renderer.rules.link_open!,
  link_close: doc.renderer.rules.link_close!,
}

// The heading a link points at, as the id it has in the page, or null.
function headingOf(href: string, env: Env | undefined): string | null {
  return headingsOf(env).get(decodeComponent(href.trim().slice(1)).toLowerCase()) ?? null
}

// The link_close that closes the link_open at `index`.
function closing(tokens: Token[], index: number): Token | null {
  for (let next = index + 1, depth = 0; next < tokens.length; next += 1) {
    if (tokens[next].type === 'link_open') depth += 1
    else if (tokens[next].type === 'link_close' && depth-- === 0) return tokens[next]
  }
  return null
}

doc.renderer.rules.link_open = (tokens, index, options, env, self) => {
  const token = tokens[index]
  const href = attr(token, 'href')
  const kind = pointing(href)
  if (kind === 'absolute') return replied.link_open(tokens, index, options, env, self)
  const heading = kind === 'heading' ? headingOf(href, env) : null
  const close = closing(tokens, index)
  if (heading === null) {
    // Drawn as its words: the link's own tags are left out.
    if (close) close.meta = { words: true }
    return ''
  }
  token.attrs = [['href', `#${heading}`]]
  return self.renderToken(tokens, index, options)
}

doc.renderer.rules.link_close = (tokens, index, options, env, self) => {
  const meta = tokens[index].meta as { words?: boolean } | null
  if (meta?.words) return ''
  return replied.link_close(tokens, index, options, env, self)
}

// A picture, relative or remote, is drawn by the reply's own rule: a link
// for a remote one, and the words of one it does not load for any other.

// A whole document's HTML, for the reader: each heading given an id from
// its name, the first of a name as it is and each after it with -1, -2 and
// on, as GitHub numbers them, and the focus it takes when a link brings
// the reader to it. The number a name takes next is kept, so that a name
// repeated costs no more than one said once: each count goes on from the
// last its name took, past any id a heading of its own has taken.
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
