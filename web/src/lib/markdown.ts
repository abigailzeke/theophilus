// Renders a reply as Markdown, cut into the tiles it is drawn in. A reply
// may have been written at the instruction of a page the agent read, so it
// is treated as hostile:
// - HTML is off, so no tag of the reply's own reaches the page;
// - only http, https and mailto links are links. Each opens in a new tab
//   with no opener and no referrer;
// - an image is never loaded, and is shown as its link;
// - no element gets a style or an event handler, so nothing in a reply can
//   run, load, or draw over the App's own controls;
// - a link whose text is not its address is followed by its destination.
// With HTML off, markdown-it sets a style only for a table column's
// alignment, which is turned into a class here, and never sets a handler.

import markdownIt, { type Token } from 'markdown-it'

const md = markdownIt({ html: false, linkify: true, typographer: false })
md.linkify.set({ fuzzyLink: false, fuzzyEmail: false, fuzzyIP: false })

const LINK = /^(https?:|mailto:)/i

md.validateLink = (url: string) => LINK.test(url.trim())

const escape = md.utils.escapeHtml

// Percent-decoding as decodeURIComponent does it, except that a sequence
// that is not UTF-8 becomes U+FFFD instead of throwing. markdown-it keeps
// such a sequence in a link's href.
const { decode } = md.utils.lib.mdurl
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
md.renderer.rules.table_open = () => '<div data-testid="reply-table" class="max-w-full overflow-x-auto wrap-normal"><table>\n'
md.renderer.rules.table_close = () => '</table></div>\n'

const ALIGN: Record<string, string> = { left: 'text-left', center: 'text-center', right: 'text-right' }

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
//   before it, as at the reply's start or after a rule.
// While the reply is arriving, and not yet `whole`, only what sureSoFar()
// keeps of it is cut, its first `sure` characters at the least, so that no
// tile drawn is ever taken away.
export function replyTiles(text: string, whole = false, sure = 0): string[] {
  const env = {}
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
