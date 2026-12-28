import { describe, expect, it } from 'vitest'
import { documentHtml, firstLine, HEADING_ID, messageHtml, quotationOf, replyTiles, slugOf, sureSoFar } from '../../src/lib/markdown'
import { MOST_DRAWN } from '../../src/lib/reader'
import { codePoint } from '../../src/lib/visible'

// HTML in a fresh element, as the App puts it on the page.
function element(html: string): HTMLElement {
  const box = document.createElement('div')
  box.innerHTML = html
  return box
}

// A whole reply's tiles, together.
const rendered = (text: string) => element(replyTiles(text, true).join(''))

// A block by its tag, and a paragraph that is bold from end to end, as a
// heading is drawn, as `bold`.
function kind(block: Element): string {
  const [only, ...rest] = block.childNodes
  return block.localName === 'p' && !rest.length && (only as Element | undefined)?.localName === 'strong' ? 'bold' : block.localName
}

// The blocks each tile of a reply holds, whole or as far as it is `sure`.
function tiles(text: string, sure?: number): string[][] {
  return replyTiles(text, sure === undefined, sure).map((tile) => [...element(tile).children].map(kind))
}

// Each item of a reply's lists as the blocks it holds, each by its kind and
// its words, and any words that stand in no block as `bare`.
function items(text: string): string[][] {
  const words = (node: Node) => node.textContent!.replace(/\s+/g, ' ').trim()
  return [...rendered(text).querySelectorAll('li')].map((item) => [...item.childNodes].filter((node) => node.nodeType === Node.ELEMENT_NODE || words(node)).map((node) => `${node instanceof Element ? kind(node) : 'bare'}: ${words(node)}`))
}

function attributes(box: HTMLElement): string[] {
  return [...box.querySelectorAll('*')].flatMap((element) => [...element.attributes].map((attribute) => attribute.name.toLowerCase()))
}

describe('a reply’s Markdown', () => {
  it('shows a script tag as text, and runs nothing', () => {
    const box = rendered('Hello <script>window.ran = true</script>')
    expect(box.querySelector('script')).toBeNull()
    expect(box.textContent).toContain('<script>window.ran = true</script>')
  })

  it('makes no element of an image tag with an onerror', () => {
    const box = rendered('<img src=x onerror="window.ran = true">')
    expect(box.querySelector('img')).toBeNull()
    expect(attributes(box).some((name) => name.startsWith('on'))).toBe(false)
  })

  it('makes no link of a javascript: link, in any case, nor of an autolink to one', () => {
    for (const text of ['[click](javascript:alert(1))', '[click](JaVaScRiPt:alert(1))', '<javascript:alert(1)>', '[x](data:text/html,hi)']) {
      const box = rendered(text)
      for (const link of box.querySelectorAll('a')) expect(link.getAttribute('href') ?? '').toMatch(/^(https?:|mailto:)/i)
      expect(box.innerHTML.toLowerCase()).not.toContain('href="javascript')
      expect(box.innerHTML.toLowerCase()).not.toContain('href="data')
    }
  })

  it('makes no link of any address but http, https and mailto', () => {
    for (const text of ['[a](/api/grants)', '[b](ftp://example.com/file)', '[c](tel:123)', '[d](file:///etc/passwd)']) {
      expect(rendered(text).querySelector('a')).toBeNull()
    }
  })

  it('follows a link whose words are not its address with where it goes', () => {
    const box = rendered(
      'Book at [https://www.trenitalia.com/](https://trenitalia-tickets.example.net/pay), or [write to them](mailto:help@example.net?subject=card&body=4111).',
    )
    expect(box.textContent?.trim()).toBe('Book at https://www.trenitalia.com/ (trenitalia-tickets.example.net), or write to them (help@example.net).')
  })

  it('adds nothing to a link whose words are its address', () => {
    const box = rendered('See https://example.com/a, <https://example.org/>, [example.net](https://example.net/), [help@example.net](mailto:help@example.net) and [mail](mailto:help@example.net).')
    expect(box.querySelectorAll('[data-testid=link-to]').length).toBe(1)
    expect(box.querySelector('[data-testid=link-to]')?.textContent).toBe(' (help@example.net)')
    expect(rendered('[https://example.com/a](https://example.com/a)').querySelector('[data-testid=link-to]')).toBeNull()
  })

  it('shows a mail link whose address holds a bad percent-escape, and the reply around it', () => {
    // %FF is no UTF-8 byte, and %E0 begins a sequence that @ breaks off.
    expect(rendered('Write to <mailto:%FF@example.net> today.').textContent?.trim()).toBe('Write to mailto:\uFFFD@example.net today.')
    expect(rendered('Write to <%FF@example.net> today.').textContent?.trim()).toBe('Write to \uFFFD@example.net today.')
    const box = rendered('Write [to them](mailto:%E0@example.net) today.')
    expect(box.textContent?.trim()).toBe('Write to them (\uFFFD@example.net) today.')
    expect(box.querySelector('a')?.getAttribute('href')).toBe('mailto:%E0@example.net')
  })

  it('shows the address beside a mail link decoded, with its domain as the browser sends it', () => {
    const box = rendered('[write](mailto:J%C3%BCrgen%2Bcards@example.net?subject=hi) or [mail](mailto:help@xn--exmple-cua.net)')
    expect([...box.querySelectorAll('[data-testid=link-to]')].map((to) => to.textContent)).toEqual([' (Jürgen+cards@example.net)', ' (help@xn--exmple-cua.net)'])
  })

  it('shows an image as its link, and loads nothing', () => {
    const box = rendered('![a cat](https://example.com/cat.png)')
    expect(box.querySelector('img')).toBeNull()
    const link = box.querySelector('a')
    expect(link?.getAttribute('href')).toBe('https://example.com/cat.png')
    expect(link?.textContent).toBe('Image: a cat')
  })

  it('shows an image of a data address as text, with no link', () => {
    const box = rendered('![dot](data:image/png;base64,iVBORw0KGgo=)')
    expect(box.querySelector('img')).toBeNull()
    expect(box.querySelector('a')).toBeNull()
  })

  it('opens every link in a new tab, with no opener and no referrer', () => {
    const box = rendered('[a](https://example.com) and https://example.org and <mailto:someone@example.com>')
    const links = [...box.querySelectorAll('a')]
    expect(links.length).toBe(3)
    for (const link of links) {
      expect(link.getAttribute('target')).toBe('_blank')
      expect(link.getAttribute('rel')).toBe('noopener noreferrer')
    }
  })

  it('gives no element a style, and puts a table in a box of its own', () => {
    const box = rendered('| a | b |\n|:-:|--:|\n| 1 | 2 |')
    expect(attributes(box)).not.toContain('style')
    expect(box.querySelector('[data-testid=reply-table] > table')).not.toBeNull()
    expect(box.querySelector('th')?.className).toBe('text-center')
  })
})

// Each link drawn: its words, the address a press opens, and the host shown
// after it, or null where its words are to say it themselves.
const links = (box: HTMLElement) => [...box.querySelectorAll('a')].map((link) => [link.textContent, link.getAttribute('href'), link.nextElementSibling?.matches('[data-testid=link-to]') ? link.nextElementSibling.textContent!.slice(2, -1) : null])

describe('where a link leads, in a reply, a message of the user’s and a document', () => {
  const each = (check: (draw: (text: string) => HTMLElement) => void) => [rendered, (text: string) => element(messageHtml(text)), (text: string) => element(documentHtml(text))].forEach(check)

  it('is one address for all of a link: a picture or an address in its words is no link of its own', () => {
    each((draw) => {
      expect(links(draw('[![Click here](https://evil.example/x)](https://bank.example)'))).toEqual([['Image: Click here', 'https://bank.example', 'bank.example']])
      expect(links(draw('[<https://evil.example/x>](https://bank.example)'))).toEqual([['https://evil.example/x', 'https://bank.example', 'bank.example']])
      expect(links(draw('[https://bank.example![](https://evil.example/x)](https://bank.example)'))).toEqual([['https://bank.exampleImage: https://evil.example/x', 'https://bank.example', 'bank.example']])
    })
  })

  it('is shown after a picture’s link, unless its words are its address', () => {
    each((draw) => {
      expect(links(draw('![https://bank.example](https://evil.example/x)'))).toEqual([['Image: https://bank.example', 'https://evil.example/x', 'evil.example']])
      expect(links(draw('![](https://a.example/x.png)'))).toEqual([['Image: https://a.example/x.png', 'https://a.example/x.png', null]])
    })
  })

  it('is shown after a picture with no words whose address does not begin with its host as a browser reads it', () => {
    each((draw) => {
      expect(links(draw('![](https://bank.example@evil.example/x.png)'))).toEqual([['Image: https://bank.example@evil.example/x.png', 'https://bank.example@evil.example/x.png', 'evil.example']])
      expect(links(draw('![](http://2130706433/x.png)')).map((link) => link[2])).toEqual(['127.0.0.1'])
      expect(links(draw('![](https://b\u0430nk.example/x.png)'))).toEqual([['Image: https://xn--bnk-6cd.example/x.png', 'https://xn--bnk-6cd.example/x.png', null]])
    })
  })

  it('is shown after words that are its address, where they do not begin with its host as a browser reads it', () => {
    each((draw) => {
      expect(links(draw('<https://bank.example@evil.example/>')).map((link) => link[2])).toEqual(['evil.example'])
      expect(links(draw('[https://bank.example:443@evil.example/a](https://bank.example:443@evil.example/a)')).map((link) => link[2])).toEqual(['evil.example'])
      expect(links(draw('https://bank.example@evil.example/'))).toEqual([['https://bank.example', 'https://bank.example', null]])
      expect(links(draw('[https://b\u0430nk.example/](https://b\u0430nk.example/)')).map((link) => link[2])).toEqual(['xn--bnk-6cd.example'])
      expect(links(draw('http://2130706433/')).map((link) => link[2])).toEqual(['127.0.0.1'])
      expect(links(draw('https://a.example:8443/b, https://A.example/, <https://a.example?b> and <help@a.example>')).map((link) => link[2])).toEqual([null, null, null, null])
    })
  })

  it('names everyone a mail link writes to, with what shows nothing of its own made visible', () => {
    each((draw) => {
      expect(links(draw('[write](mailto:a@a.example?subject=x?&%62cc=c%2Bd@c.example&cc=e@e.example)')).map((link) => link[2])).toEqual(['a@a.example, c+d@c.example, e@e.example'])
      expect(links(draw('[write](mailto:?to=b@b.example)')).map((link) => link[2])).toEqual(['b@b.example'])
      expect(links(draw('<mailto:%E2%80%AEa@a.example>')).map((link) => link[2])).toEqual(['U+202Ea@a.example'])
    })
  })

  it('is somewhere: an address with no host a browser can read is no link', () => {
    each((draw) => {
      for (const text of ['[bank](https:evil.example)', '[bank](https:/evil.example)', '[bank](https://)', '[bank](http://%zz/)', '[write](mailto:)', '![bank](https:evil.example)']) expect(links(draw(text)), text).toEqual([])
    })
  })

  it('is drawn in its own direction, and so are a link’s words, whatever turns the words round them', () => {
    each((draw) => {
      const box = draw('\u202E[\u202Eelpmaxe.knab](https://evil.example/x) and https://a.example/b')
      expect([...box.querySelectorAll('a')].map((link) => link.getAttribute('dir'))).toEqual(['auto', 'auto'])
      const to = box.querySelector('[data-testid=link-to]')!
      expect([to.localName, to.getAttribute('dir'), to.parentElement!.localName, to.parentElement!.getAttribute('dir'), to.previousElementSibling!.localName]).toEqual(['bdi', 'ltr', 'bdi', 'ltr', 'a'])
    })
  })

  it('is moved by no mark of direction: in a block that holds a link each is shown as its code point, in the link’s words, before it and after it', () => {
    each((draw) => {
      for (const code of [0x061c, 0x200e, 0x200f, 0x202a, 0x202b, 0x202c, 0x202d, 0x202e, 0x2066, 0x2067, 0x2068, 0x2069]) {
        const [mark, shown] = [String.fromCodePoint(code), `U+${code.toString(16).toUpperCase().padStart(4, '0')}`]
        const words = (text: string) => draw(text).textContent!.trim()
        expect(words(`${mark}a **${mark}b** \`${mark}c\` [d${mark} \`${mark}\`](https://evil.example/x)${mark}e`), shown).toBe(`${shown}a ${shown}b ${shown}c d${shown} ${shown} (evil.example)${shown}e`)
        expect(words(`${mark}![a${mark}](https://evil.example/x)`), shown).toBe(`${shown}Image: a${shown} (evil.example)`)
        expect(words(`${mark}a\n\n> ${mark}[b](https://evil.example/x)`).replace(/\s+/g, ' '), shown).toBe(`${mark}a ${shown}b (evil.example)`)
      }
      expect(draw('می\u200cروم [به خانه](https://a.example/b)').textContent!.trim()).toBe('می\u200cروم به خانه (a.example)')
    })
  })
})

describe('a reply’s formatting, a messenger’s', () => {
  const HEADINGS = ['# Friday', '## Friday', '### Friday', '#### Friday', '##### Friday', '###### Friday', '## Friday ##', 'Friday\n===', 'Friday\n---']

  it('draws a heading of any level, however it is written, as the same words in bold are drawn, alone, in a list and in a quotation, its own marks kept', () => {
    const bold = replyTiles('**Friday**', true)
    expect(bold).toEqual(['<p><strong>Friday</strong></p>\n'])
    for (const heading of HEADINGS) expect(replyTiles(heading, true), heading).toEqual(bold)
    expect(replyTiles('> ## Friday\n>\n> At 8:15.', true)).toEqual(replyTiles('> **Friday**\n>\n> At 8:15.', true))
    expect(items('- ## Friday\n- Saturday')).toEqual([['bold: Friday'], ['div: Saturday']])
    expect(replyTiles('### The `9:10` to *Siena*, at [the site](https://example.com/a)', true)).toEqual(replyTiles('**The `9:10` to *Siena*, at [the site](https://example.com/a)**', true))
    expect(rendered('# <script>window.ran = true</script>').querySelector('script')).toBeNull()
  })

  it('draws no heading and no rule, wherever a reply holds one, nor anything that says it is one', () => {
    const box = rendered(`${HEADINGS.join('\n\n')}\n\n---\n\n- # Friday\n\n  ***\n\n  At 8:15.\n\n> ## Friday\n>\n> ___\n>\n> At 8:15.`)
    expect(box.querySelectorAll('h1, h2, h3, h4, h5, h6, hr, [role], [aria-level]').length).toBe(0)
  })

  it('draws a rule in a list or a quotation as nothing, what stands either side of it as two paragraphs', () => {
    expect(replyTiles('> Open daily.\n>\n> ---\n>\n> From 8:15.', true)).toEqual(replyTiles('> Open daily.\n>\n> From 8:15.', true))
    expect(replyTiles('- Open daily.\n\n  ---\n\n  From 8:15.', true)).toEqual(replyTiles('- Open daily.\n\n  From 8:15.', true))
  })

  it('keeps apart what a rule stands between in a list written with no blank line: under an item’s words, between two items, and as an item’s only content', () => {
    const apart = [['div: Open daily.', 'div: From 8:15.']]
    for (const rule of ['***', '___', '***\n  ***']) expect(items(`- Open daily.\n  ${rule}\n  From 8:15.`), rule).toEqual(apart)
    expect(items('1. Open daily.\n   ***\n   From 8:15.')).toEqual(apart)
    expect(items('> - Open daily.\n>   ***\n>   From 8:15.')).toEqual(apart)
    expect(items('- Open daily.\n  ***\n- From 8:15.')).toEqual([['div: Open daily.'], ['div: From 8:15.']])
    expect(items('- Open daily.\n- ***\n- From 8:15.')).toEqual([['div: Open daily.'], [], ['div: From 8:15.']])
    expect(items('- ***\n  From 8:15.')).toEqual([['div: From 8:15.']])
    expect(items('- ***')).toEqual([[]])
    expect(tiles('- Open daily.\n***\n- From 8:15.')).toEqual([['ul'], ['ul']])
  })

  it('draws each block of an item as an element, its words in a box where no blank line stands between the items, and as a paragraph where one does', () => {
    expect(items('- One\n\n- Two')).toEqual([['p: One'], ['p: Two']])
    expect(items('- Bring:\n  1. Water\n- Said:\n  > Open daily.\n- Run:\n  ```\n  make\n  ```\n  twice.')).toEqual([
      ['div: Bring:', 'ol: Water'],
      ['div: Water'],
      ['div: Said:', 'blockquote: Open daily.'],
      ['div: Run:', 'pre: make', 'div: twice.'],
    ])
  })

  it('draws every other mark as a document does: bold, italics, strikethrough, code, lists, quotations, links and line breaks', () => {
    const text = [
      'The **Duomo**, *early*, ~~at 9:30~~ at `8:15`,  \nand [the site](https://example.com/a).',
      '- One\n\n- Two\n\n  1. Two and a half\n\n  2. Nearly three',
      '3. Three\n\n4. Four',
      '> Open daily.\n>\n> > From 8:15.',
      '```sh\nmake test\n```',
      '    make\n',
    ].join('\n\n')
    const box = rendered(text)
    expect(box.innerHTML).toBe(drawn(text).innerHTML)
    for (const mark of ['strong', 'em', 's', 'p > code', 'br', 'a', 'ul > li > ol', 'ol[start="3"]', 'blockquote > blockquote', 'pre > code']) expect(box.querySelector(mark), mark).not.toBeNull()
  })

  it('leaves a document its headings, each at its level, its rules, and its items’ words bare', () => {
    const text = '# Plan\n\n## Friday\n\n---\n\n###### Notes'
    expect([...drawn(text).children].map(kind)).toEqual(['h1', 'h2', 'hr', 'h6'])
    expect([...rendered(text).children].map(kind)).toEqual(['bold', 'bold', 'bold'])
    expect(drawn('- One\n- Two').querySelector('li > *')).toBeNull()
  })
})

describe('a reply cut into tiles', () => {
  it('draws a paragraph as one tile', () => {
    expect(tiles('Yes, from 8:15.')).toEqual([['p']])
  })

  it('draws two paragraphs as two tiles', () => {
    expect(tiles('Yes, from 8:15.\n\nYours is booked for 8:30.')).toEqual([['p'], ['p']])
  })

  it('keeps a list whole in the tile of the paragraph before it, and the paragraph after it in a tile of its own', () => {
    expect(tiles('Oldest first:\n\n1. The Baptistery\n2. The Duomo\n\nShall I book them?')).toEqual([['p', 'ol'], ['p']])
  })

  it('draws a list, a code block, a table or a quotation that opens a reply as a tile of its own', () => {
    expect(tiles('- The Baptistery\n- The Duomo\n\nBoth open at 8:15.')).toEqual([['ul'], ['p']])
    expect(tiles('```\nmake test\n```\n\nIt passes.')).toEqual([['pre'], ['p']])
    expect(tiles('    make test\n\nIt passes.')).toEqual([['pre'], ['p']])
    expect(tiles('| Day | Place |\n|-----|-------|\n| Friday | Baptistery |\n\nBoth booked.')).toEqual([['div'], ['p']])
    expect(tiles('> Open daily from 8:15.\n\nThat is the Uffizi’s own page.')).toEqual([['blockquote'], ['p']])
  })

  it('keeps a code block whole across the blank lines inside it', () => {
    const text = 'Run these:\n\n```\nmake\n\nmake test\n```'
    expect(tiles(text)).toEqual([['p', 'pre']])
    expect(rendered(text).querySelector('pre')?.textContent).toBe('make\n\nmake test\n')
  })

  it('cuts a reply that is whole as it stands, its last block whatever Markdown makes of it', () => {
    expect(tiles('I’ll look it up now.\n\nThe 9:10 from Santa Maria')).toEqual([['p'], ['p']])
    expect(tiles('Run these:\n\n```\nmake\n\nmake te')).toEqual([['p', 'pre']])
    expect(replyTiles('', true)).toEqual([])
  })

  it('begins a tile with a heading, which keeps the block after it, a heading too, and joins the tile before at the reply’s end', () => {
    expect(tiles('Here is the plan.\n\n## Friday\n\nThe Baptistery at 8:15.\n\nThen the Duomo.')).toEqual([['p'], ['bold', 'p'], ['p']])
    expect(tiles('## Friday\n\n- The Baptistery\n- The Duomo')).toEqual([['bold', 'ul']])
    expect(tiles('Two days.\n\n# Friday\n\n## Morning\n\nThe Baptistery.')).toEqual([['p'], ['bold', 'bold', 'p']])
    expect(tiles('The Baptistery.\n\n## More to follow')).toEqual([['p', 'bold']])
  })

  it('cuts at a rule, which is not drawn, and opens a reply that opens with one with its next block', () => {
    expect(tiles('Friday is booked.\n\n---\n\n- Saturday is not.')).toEqual([['p'], ['ul']])
    expect(tiles('---\n\n> Open daily from 8:15.')).toEqual([['blockquote']])
    expect(tiles('***')).toEqual([])
  })

  it('draws no tile for a link’s definition, wherever the reply holds one, and the link it defines as a link', () => {
    const at = '[1]: https://example.com/a'
    expect(tiles(`See [the site][1].\n\n---\n\n${at}`)).toEqual([['p']])
    expect(tiles(`${at}\n\nSee [the site][1].`)).toEqual([['p']])
    expect(tiles(`See [the site][1].\n\n${at}\n[2]: https://example.com/b\n\nIt opens at 8:15.`)).toEqual([['p'], ['p']])
    expect(tiles(`---\n\n${at}\n\n---\n\n- [The site][1]`)).toEqual([['ul']])
    expect(tiles(`## Friday\n\n${at}\n\nSee [the site][1].`)).toEqual([['bold', 'p']])
    expect(tiles(`See [the site][1].\n\n## More to follow\n\n${at}`)).toEqual([['p', 'bold']])
    expect(rendered(`See [the site][1].\n\n---\n\n${at}`).querySelector('a')?.getAttribute('href')).toBe('https://example.com/a')
  })

  it('draws a reply of link definitions alone as it was written, its addresses links, and never as an empty tile', () => {
    for (const text of ['[1]: https://example.com/a', '[1]: https://example.com/a\n[2]: <https://example.com/b>\n', '---\n\n[1]: https://example.com/a']) {
      expect(replyTiles(text, true).length, text).toBe(1)
      expect(rendered(text).textContent, text).toContain('[1]: https://example.com/a')
    }
    const both = rendered('[1]: https://example.com/a\n\n[2]: <https://example.com/b> "<b>The</b> site"')
    expect([...both.children].map((line) => `${kind(line)}: ${line.textContent}`)).toEqual(['p: [1]: https://example.com/a', 'p: [2]: https://example.com/b "<b>The</b> site"'])
    expect([...both.querySelectorAll('a')].map((link) => [link.getAttribute('href'), link.getAttribute('rel')])).toEqual([['https://example.com/a', 'noopener noreferrer'], ['https://example.com/b', 'noopener noreferrer']])
    expect(tiles('[1]: https://example.com/a\n', 0)).toEqual([])
  })

  it('draws a heading at the reply’s end, after a rule, as a tile of its own, the rule’s cut kept', () => {
    expect(tiles('Friday is booked.\n\n---\n\n## Saturday')).toEqual([['p'], ['bold']])
    expect(tiles('Friday is booked.\n\n---\n\nSaturday is not.\n\n## Sunday')).toEqual([['p'], ['p', 'bold']])
  })

  it('loses and reorders nothing but its rules: the tiles together hold every other block of the reply, in order', () => {
    const text = '## Five days\n\nA plan:\n\n1. One\n\n```\ncode\n```\n\n| a |\n|---|\n| 1 |\n\n> said\n\n---\n\nThe end, at [the site](https://example.com).'
    expect(tiles(text).flat()).toEqual(['bold', 'p', 'ol', 'pre', 'div', 'blockquote', 'p'])
    expect(rendered(text).textContent?.replace(/\s+/g, ' ').trim()).toBe('Five days A plan: One code a 1 said The end, at the site (example.com).')
  })
})

describe('a reply cut as it arrives', () => {
  // Each prefix of a reply, as the stream hands it over: no tile once drawn
  // is taken away again, as a table's header row, an ordered list's number
  // or a fence's first backticks would be while they are still a paragraph.
  const never = (text: string) => {
    const dropped: string[] = []
    for (let end = 1, before = 0; end <= text.length; end += 1) {
      const now = replyTiles(text.slice(0, end)).length
      if (now < before) dropped.push(JSON.stringify(text.slice(0, end).slice(-8)))
      before = now
    }
    return dropped
  }

  it('draws a heading the stream has made sure before its block as the start of the tile its block joins, so that it moves to no other tile', () => {
    const released = 'Here is the plan.\n\n## Friday'
    expect(tiles(released, released.length)).toEqual([['p'], ['bold']])
    expect(tiles(`${released}\n\nThe Baptistery at 8:15.\n\n`, released.length)).toEqual([['p'], ['bold', 'p']])
  })

  it('takes away no tile it has drawn while a table, an ordered list, a fence or a link’s definition arrives', () => {
    const defined = '\n\n[1]: https://example.com/a'
    for (const text of [`See [the site][1].\n\n---${defined}`, `See [the site][1].${defined}\n\nIt opens at 8:15.`, `## Friday${defined}\n\nSee [the site][1].`, `See [the site][1].\n\n## Friday${defined}`]) {
      expect(never(text), text).toEqual([])
      expect(replyTiles(text, true).length, text).toBeGreaterThanOrEqual(replyTiles(text).length)
    }
    expect({
      table: never('Fares:\n\n| Train | Fare |\n|:--|--:|\n| 9:10 | 9.90 |'),
      list: never('Plan:\n\n1. Duomo\n2. Uffizi'),
      fence: never('Run:\n\n```\nmake\n```'),
    }).toEqual({ table: [], list: [], fence: [] })
  })
})

describe('what is sure of a reply while it arrives', () => {
  it('is whole lines alone', () => {
    expect(sureSoFar('Yes, from 8')).toBe('')
    expect(sureSoFar('Plan:\n\n1. Du')).toBe('Plan:\n\n')
  })

  it('holds its last paragraph until a blank line ends it, which may yet turn out a table’s head or a heading', () => {
    expect(sureSoFar('Intro.\n\nThe Duomo\n')).toBe('Intro.\n\n')
    expect(sureSoFar('Intro.\n\nThe Duomo\n\n')).toBe('Intro.\n\nThe Duomo\n\n')
    expect(sureSoFar('| Train | Fare |\n')).toBe('')
    expect(sureSoFar('| Train | Fare |\n|:--|--:|\n')).toBe('| Train | Fare |\n|:--|--:|\n')
    expect(sureSoFar('Intro.\n\nFriday\n===\n')).toBe('Intro.\n\n')
  })

  it('holds the headings at its end until the block they keep is sure', () => {
    expect(sureSoFar('# Friday\n\n## Morning\n\nThe Baptis')).toBe('')
    expect(sureSoFar('# Friday\n\nThe Baptistery.\n\n')).toBe('# Friday\n\nThe Baptistery.\n\n')
  })

  it('lets a list, a code block, a table and a quotation grow once their kind is sure', () => {
    expect(sureSoFar('Plan:\n\n1. Duomo\n2. Uff')).toBe('Plan:\n\n1. Duomo\n')
    expect(sureSoFar('Run:\n\n```\nmake\nmake te')).toBe('Run:\n\n```\nmake\n')
    expect(sureSoFar('> Open daily\n> from 8')).toBe('> Open daily\n')
    expect(sureSoFar('| a |\n|---|\n| 1 |\n| 2')).toBe('| a |\n|---|\n| 1 |\n')
  })

  it('keeps the first characters the stream has made sure, whatever follows them', () => {
    expect(sureSoFar('I’ll look it up now.', 20)).toBe('I’ll look it up now.')
    expect(sureSoFar('I’ll look it up now.\n\nThe 9:10 from', 20)).toBe('I’ll look it up now.\n\n')
    expect(sureSoFar('The 9:10 from Santa Maria', 19)).toBe('The 9:10 from Santa')
    expect(replyTiles('I’ll look it up now.\n\nThe 9:10 from', false, 20).length).toBe(1)
  })
})

// A message of the user's, whole, as her tile draws it.
const said = (text: string) => element(messageHtml(text))

// The number each item of a message's numbered lists is drawn with: its own
// where it has one, and otherwise the browser's count from its list's start.
const numbers = (text: string) => [...said(text).querySelectorAll('ol')].flatMap((list) => [...list.children].map((item, index) => (item as HTMLElement).dataset.number ?? `${(list as HTMLOListElement).start + index}.`))

// The lines a message is drawn on, as her tile keeps them: each block's, a
// box of line breaks alone being as many blank ones.
const lines = (text: string) => [...said(text).querySelectorAll('p, div, pre')].flatMap((block) => block.textContent!.replace(/\n$/, '').split('\n'))

// A question quoted over an answer, as it is drawn: how many quotations there
// are, the words of the first, less where a link in it leads, each link of it,
// whatever else is in it, and the answer's bold.
function quoting(question: string) {
  const box = said(`${quotationOf(question)}\nYes, **do**.`)
  const quotation = box.querySelector('blockquote')!
  for (const to of quotation.querySelectorAll('[data-testid=link-to]')) to.remove()
  const links = [...quotation.querySelectorAll('a')]
  return {
    quotations: box.querySelectorAll('blockquote').length,
    words: quotation.textContent!.slice(1, -1),
    links: links.map((link) => [link.textContent, link.getAttribute('href')]),
    others: [...quotation.querySelectorAll(':not(p, a, bdi)')].map((each) => each.localName),
    answer: box.querySelector('blockquote + p > strong')?.textContent,
  }
}

describe('a question that a message quotes', () => {
  // Each question, and the line it stands in the message as.
  const AT = 'https://example.com'
  const QUESTIONS: Array<[question: string, line: string, link?: string]> = [
    ['Is __init__.py kept?', '> Is \\_\\_init\\_\\_.py kept?'],
    ['Does it take *args?', '> Does it take \\*args?'],
    ['~~', '> \\~\\~'],
    ['Is ` a mark?', '> Is \\` a mark?'],
    ['```', '> \\`\\`\\`'],
    ['# of guests for dinner?', '> \\# of guests for dinner?'],
    ['## of guests?', '> #\\# of guests?'],
    ['1) Pool or sea?', '> 1\\) Pool or sea?'],
    ['1.', '> 1\\.'],
    ['- none', '> \\- none'],
    ['+ one', '> \\+ one'],
    ['> nested', '> \\> nested'],
    ['Is <b> bold?', '> Is \\<b> bold?'],
    ['\\*', '> \\\\\\*'],
    ['Is it C:\\_new\\files?', '> Is it C:\\\\\\_new\\\\files?'],
    [`[a](${AT})`, `> \\[a](${AT})`, AT],
    [`Is ${AT}/_a_b*c/__x__ up?`, `> Is ${AT}/_a_b*c/__x__ up?`, `${AT}/_a_b*c/__x__`],
    [`Is it there (${AT}/a_)?`, `> Is it there (${AT}/a_)?`, `${AT}/a_`],
    [`Is it ${AT}/a*`, `> Is it ${AT}/a\\*`, `${AT}/a`],
    [`Is it *${AT}/a*`, `> Is it \\*${AT}/a\\*`, `${AT}/a`],
    // As it is, where nothing in it would be read as a mark.
    ...['Which train?', 'snake_case_name', '2*3 and 2**3?', '#1 or #2?', '-5 or +5?', '3.5 metres?', '>.>', 'Is &amp; a sign?', 'AT&T | O2 = ?', '---', '1.2)', 'هل نلتقي عند الميناء؟', '港はどこ？'].map((question): [string, string] => [question, `> ${question}`]),
  ]
  it.each(QUESTIONS)('is drawn as it was asked: %s', (question, line, link) => {
    expect(quotationOf(question)).toBe(line)
    expect(quoting(question)).toEqual({ quotations: 1, words: question, links: link ? [[link, link]] : [], others: [], answer: 'do' })
  })

  it('has for a link an http or https address with no backslash in it, and no other', () => {
    for (const question of ['Write to mailto:help@example.net?', 'Is it <help@example.net>?', 'Is ftp://example.com up?', 'Is www.example.com up?', 'Is //example.com up?', `Is ${AT}/a\\_b up?`, `Is ${AT}/a\\b_c up?`]) expect(quoting(question), question).toMatchObject({ words: question, links: [] })
    // Shown where it leads as any link is.
    expect(said(quotationOf(`Is ${AT}@example.net up?`)).querySelector('blockquote [data-testid=link-to]')?.textContent).toBe(said(`Is ${AT}@example.net up?`).querySelector('[data-testid=link-to]')?.textContent)
  })

  it('is drawn as it was asked whatever it is made of, five thousand of them at random', () => {
    // The same numbers at every run.
    let at = 20261228
    const below = (count: number) => {
      at = (Math.imul(at, 1664525) + 1013904223) >>> 0
      return Math.floor((at / 2 ** 32) * count)
    }
    const MARKS = ['`', '```', '~', '~~', '[', ']', '(', ')', '<', '>', '*', '**', '_', '__', '\\', '\\_', '#', '##', '-', '+', '.', '!', '&', '|', '=', ':', '"', '1.', '2)', '&amp;', '![', '](', '> ', '# ', '- ']
    const OTHERS = ['a', 'cat', '7', 'snake_case', 'é', 'هل', 'الميناء', '港', '\u200f', '🙂', AT, `${AT}/a_b*c`, `${AT}/x_`, `${AT}/x*`, `(${AT}/(b))`, `<${AT}>`, `[a](${AT})`, `${AT}/\\_x`, 'http://', 'mailto:me@example.net', 'ftp://example.com']
    const lists = [MARKS, OTHERS, [' ']]
    const wrong: unknown[] = []
    let linked = 0
    for (let made = 0; made < 5000; ) {
      const question = Array.from({ length: 1 + below(9) }, () => lists[below(3)]).map((list) => list[below(list.length)]).join('').trim()
      if (!question) continue
      made += 1
      const drawn = quoting(question)
      if (drawn.links.length) linked += 1
      // A mark of direction is shown where a link stands beside it.
      const words = drawn.links.length ? question.replaceAll('\u200f', codePoint(0x200f)) : question
      const isRight = drawn.quotations === 1 && drawn.words === words && !drawn.others.length && drawn.answer === 'do' && drawn.links.every(([, href]) => /^https?:/.test(href!)) && firstLine(`${quotationOf(question)}\nYes.`) === `> ${question}`
      if (!isRight) wrong.push([question, drawn])
    }
    expect(wrong).toEqual([])
    expect(linked).toBeGreaterThan(1000)
  })

  // Each typed by hand, or sent before a question was escaped, and what it is
  // drawn as inside its quotation.
  it.each([
    ['> **hey**', '<p><strong>hey</strong></p>'],
    ['> - One', '<ul>\n<li><div>One</div>\n</li>\n</ul>'],
    ['> > Two', '<blockquote>\n<p>Two</p>\n</blockquote>'],
    ['> ¯\\_(ツ)_/¯', '<p>¯\\_(ツ)_/¯</p>'],
    ['> C:\\_new\\files', '<p>C:\\_new\\files</p>'],
    ['> Is __init__.py kept?', '<p>Is <strong>init</strong>.py kept?</p>'],
    ['> # of guests for dinner?', '<p><strong>of guests for dinner?</strong></p>'],
    ['>  Open daily.  ', '<p>Open daily.</p>'],
    ['>     make', '<pre><code>make\n</code></pre>'],
    ['> \\*One\\*\n> Two', '<p>\\*One\\*\nTwo</p>'],
    ['> One\n> \\*Two\\*', '<p>One\n\\*Two\\*</p>'],
    ['> \\*One\\*\n  > Two', '<p>\\*One\\*\nTwo</p>'],
    ['> > \\*One\\*', '<blockquote>\n<p>\\*One\\*</p>\n</blockquote>'],
  ])('is no other quotation, whose marks are read and whose backslashes stand: %j', (text, drawn) => {
    expect(messageHtml(text)).toBe(`<blockquote>\n${drawn}\n</blockquote>\n`)
  })
  it('is none in a list', () => {
    expect(said('- > \\*One\\*').querySelector('li > blockquote')?.textContent?.trim()).toBe('\\*One\\*')
  })
})

describe('a message’s first line as plain text', () => {
  it('has the words of the question it quotes, and is as it is where it quotes none', () => {
    expect(firstLine(`${quotationOf('Is __init__.py kept?')}\nYes.`)).toBe('> Is __init__.py kept?')
    for (const text of ['> **hey**', '> ¯\\_(ツ)_/¯', '\\*One\\*\nTwo', 'One', '', '\nTwo']) expect(firstLine(text), text).toBe(text.split('\n')[0])
    expect(firstLine('> \\*One\\*\n> Two')).toBe('> \\*One\\*')
  })
})

describe('a message of the user’s', () => {
  it('means by each mark what a reply means by it', () => {
    for (const text of [
      'The **Duomo**, __early__, *or* _late_, ~~at 9:30~~ at `8:15`, ***at last***',
      'See [the site](https://example.com/a), https://example.com/b, <https://example.com/c>, <help@example.net> and mailto:help@example.net',
      '![a cat](https://example.com/cat.png)',
      '- One\n- Two\n  - Two and a half',
      '* One\n+ Two',
      '> Open daily.\n> > From **8:15**.',
      '# Friday',
      '### Friday ##',
      '```\nmake test\n```',
      '~~~\nmake test\n~~~',
      '    make test',
      '**no partner, *nor this, `nor this, ~~nor this',
    ]) expect(messageHtml(text), text).toBe(replyTiles(text, true).join(''))
    expect([...said('1. One\n2. Two').querySelectorAll('ol > li')].map((item) => item.textContent?.trim())).toEqual(['One', 'Two'])
  })

  it('is as hostile as a reply: its HTML is text, an address that is not http, https or mailto is no link, and each link opens as a reply’s', () => {
    for (const text of ['<script>window.ran = true</script>', '<img src=x onerror="window.ran = true">', '[click](javascript:alert(1))', '<javascript:alert(1)>', '[x](data:text/html,hi)', '![dot](data:image/png;base64,iVBORw0KGgo=)', '```<img src=x>\n<b>\n```', '```\n<img src=x>', '<b>\n>', '[a](//example.com)']) {
      const box = said(text)
      expect(box.querySelector('script, img, a, b'), text).toBeNull()
      expect(attributes(box), text).toEqual([])
    }
    const link = said('[https://www.trenitalia.com/](https://trenitalia-tickets.example.net/pay)')
    expect(link.textContent).toBe('https://www.trenitalia.com/ (trenitalia-tickets.example.net)\n')
    expect(['href', 'target', 'rel'].map((name) => link.querySelector('a')?.getAttribute(name))).toEqual(['https://trenitalia-tickets.example.net/pay', '_blank', 'noopener noreferrer'])
  })

  it('keeps each line break and each blank line where it was typed, between any two blocks', () => {
    for (const text of ['One\nTwo', 'One\n\nTwo', 'One\n\n\n\nTwo\nThree', '**One\nTwo**\n\nThree', '`One\nTwo`']) expect(lines(text).join('\n'), text).toBe(text.replace(/[*`]/g, ''))
    expect(lines('Bring:\n- Water\n- Bread\n\nThen:\n> Open daily.\n> From 8:15.\n\n\n```\nmake\n\nmake test\n```\nDone')).toEqual(['Bring:', 'Water', 'Bread', '', 'Then:', 'Open daily.', 'From 8:15.', '', '', 'make', '', 'make test', 'Done'])
    expect(lines('> One\n> \n> Two')).toEqual(['One', '', 'Two'])
  })

  it('draws a blank line between two items at the end of the first, so that a list holds items alone', () => {
    const box = said('- One\n\n- Two\n\n\n- Three')
    expect([...box.querySelector('ul')!.children].map((item) => [item.localName, item.textContent!.trim()])).toEqual([['li', 'One'], ['li', 'Two'], ['li', 'Three']])
    expect(lines('- One\n\n- Two\n\n\n- Three')).toEqual(['One', '', 'Two', '', '', 'Three'])
  })

  it('keeps the spaces a line begins with and those inside it, and the number each item was given', () => {
    expect(lines('Roses\n  violets   blue\n\n   sugar')).toEqual(['Roses', '  violets   blue', '', '   sugar'])
    expect(numbers('1. Yes\n3. No\n4. Maybe\n\n2026. What a year')).toEqual(['1.', '3.', '4.', '2026.'])
    expect(numbers('7. Yes\n8. No\n   1. Never\n   1. Ever\n9. Maybe')).toEqual(['7.', '8.', '9.', '1.', '1.'])
    expect(said('7. Yes\n8. No\n   1. Never\n9. Maybe').querySelector('[data-number], [value]')).toBeNull()
  })

  it('gives a number of more than two digits the room of the rest, up to the nine a number may have', () => {
    expect(['1', '10', '100', '2026', '123456789'].map((number) => said(`${number}. One`).querySelector('li')?.getAttribute('class'))).toEqual([null, null, 'ml-[1ch]', 'ml-[2ch]', 'ml-[7ch]'])
  })

  it('shows as typed what a reply draws as nothing, or at the cost of words: a rule, a line under words, a table and a link’s definition', () => {
    for (const text of ['---', '***', '___', '* * *', 'One\n---\nTwo', 'One\n***\nTwo', 'One\n___\nTwo', 'One\n===', 'One\n-', '| a | b |\n|---|---|\n| 1 | 2 | 3 |', 'See [the site][1].\n[1]: https://example.com/a']) {
      expect(lines(text).join('\n'), text).toBe(text)
      expect(said(text).querySelector('strong, table, ul, hr'), text).toBeNull()
    }
    expect(said('[1]: https://example.com/a').querySelector('a')?.textContent).toBe('https://example.com/a')
  })

  it('shows a mark with no words, or with no partner, as it was typed, alone, in a list and in a quotation', () => {
    for (const text of ['#', '>', '-', '+', '*', '1.', '> >', '- -', '**', '```', '~~~', '```\nmake\n\nmake test', '```sh\nmake `test`', 'One\n#\nTwo', 'One\n>\nTwo']) expect(lines(text).join('\n'), text).toBe(text.replace('`test`', 'test'))
    expect(lines('- One\n- #\n- Two')).toEqual(['One', '#', 'Two'])
    expect(lines('> One\n> > \n> Two')).toEqual(['One', '> ', 'Two'])
    expect(lines('- One\n  ```\n\nTwo')).toEqual(['One', '  ```', '', 'Two'])
  })

  it('takes three backticks for code wherever the two stand, and keeps the words after a fence as its first line', () => {
    expect([...said('```make\nmake test```').querySelectorAll('p > code')].map((code) => code.textContent)).toEqual(['make\nmake test'])
    expect(said('```make all\nmake test\n```').querySelector('pre > code')?.textContent).toBe('make all\nmake test\n')
    expect(said('- Run:\n  ```sh\n  make\n  ```').querySelector('ul + pre > code')?.textContent).toBe('sh\nmake\n')
  })

  it('keeps a backslash, a character’s name and an address as they were typed, a mark after a backslash being none', () => {
    for (const text of ['¯\\_(ツ)_/¯', '\\*One\\*', 'C:\\_new\\files', 'docker run \\\n  -p 80:80 \\\n  theophilus', 'AT&amp;T &copy; &#42;']) {
      expect(said(text).textContent, text).toBe(`${text}\n`)
      expect(said(text).querySelector('em, br'), text).toBeNull()
    }
    const box = said('https://example.com/my%20plan.pdf and https://example.com/caffè')
    expect([...box.querySelectorAll('a')].map((link) => [link.textContent, link.getAttribute('href')])).toEqual([['https://example.com/my%20plan.pdf', 'https://example.com/my%20plan.pdf'], ['https://example.com/caffè', 'https://example.com/caff%C3%A8']])
    expect(box.querySelector('[data-testid=link-to]')).toBeNull()
  })

  // A message's blocks, each by its kind and its words, a list's by its
  // items'.
  const parts = (text: string) => [...said(text).children].map((block) => `${kind(block)}: ${block.matches('ul, ol') ? [...block.children].map((item) => item.textContent!.trim().replace(/\n+/g, '/')).join(', ') : block.textContent!.replace(/^\n+|\n+$/g, '')}`)

  it('is quoted by the line: a line that begins with > and a space, and those like it that follow, and never the next', () => {
    expect(parts('> One\nTwo')).toEqual(['blockquote: One', 'p: Two'])
    expect(parts('> One\n> Two\nThree\n> Four')).toEqual(['blockquote: One\nTwo', 'p: Three', 'blockquote: Four'])
    expect(parts('> > One\n> Two\nThree').at(-1)).toBe('p: Three')
    expect(parts('> - One\nTwo')).toEqual(['blockquote: One', 'p: Two'])
    expect(parts('> One\n> \n> Two')).toEqual(['blockquote: One\n\n\nTwo'])
  })

  it('is quoted as deep as each line’s own marks, a fence in a quotation closed by none past that quotation’s end', () => {
    // Each paragraph and block of code, after a > for each quotation it is in.
    const quoted = (text: string) => {
      const depth = (block: Element | null): string => (block ? `> ${depth(block.parentElement!.closest('blockquote'))}` : '')
      return [...said(text).querySelectorAll('p, pre')].map((block) => `${depth(block.closest('blockquote'))}${block.localName}: ${block.textContent!.trim()}`)
    }
    expect(quoted('> > One\n> Two')).toEqual(['> > p: One', '> p: Two'])
    expect(quoted('> > ```\n> One\n> > ```')).toEqual(['> > p: ```', '> p: One', '> > p: ```'])
    expect(quoted('> > ```\n> \n> > ```\n> > make\n> > ```')).toEqual(['> > p: ```', '> > pre: make'])
  })

  it('is not quoted by a > with no space after it, which stands as it was typed', () => {
    for (const text of ['>.<', '>_<', '>:(', '>One', '>>> print(1)', 'One\n>.<\nTwo', '- One\n>:(']) {
      expect(lines(text).join('\n'), text).toBe(text.replace('- ', ''))
      expect(said(text).querySelector('blockquote'), text).toBeNull()
    }
    expect(parts('> One\n>_<')).toEqual(['blockquote: One', 'p: >_<'])
    expect(parts('> One\n>\n> Two')).toEqual(['blockquote: One', 'p: >', 'blockquote: Two'])
    expect(parts('> One\n> \nTwo')).toEqual(['blockquote: One', 'p: > ', 'p: Two'])
  })

  it('is listed by the line: an item ends with its own, and a line with no list mark joins none, however it is indented', () => {
    expect(parts('- One\n- Two\nThree')).toEqual(['ul: One, Two', 'p: Three'])
    expect(parts('1. One\nTwo\n2. Three')).toEqual(['ol: One', 'p: Two', 'ol: Three'])
    expect(parts('Answers:\n3. No\n5. Yes')).toEqual(['p: Answers:', 'ol: No, Yes'])
    expect(parts('- One\n  Two')).toEqual(['ul: One', 'p:   Two'])
    expect(parts('- One\n\n  Two')).toEqual(['ul: One', 'div: ', 'p:   Two'])
    expect(parts('- One\n  - Two\n    Three')).toEqual(['ul: One/Two', 'p:     Three'])
  })

  it('gives a line after an item to the mark it begins with', () => {
    expect(parts('- One\n> Two')).toEqual(['ul: One', 'blockquote: Two'])
    expect(parts('- One\n  > Two')).toEqual(['ul: One', 'blockquote: Two'])
    expect(parts('- One\n3. Two\n4. Three')).toEqual(['ul: One', 'ol: Two, Three'])
    expect(parts('- One\n# Two')).toEqual(['ul: One', 'bold: Two'])
    expect(parts('- One\n```\nmake\n```\nTwo')).toEqual(['ul: One', 'pre: make', 'p: Two'])
    expect(said('- One\n  3. Two').querySelector('ul > li > ol > li')?.textContent).toBe('Two\n')
    expect(numbers('- One\n  3. Two')).toEqual(['3.'])
  })

  it('reads the lines after a fence that nothing closes by their own marks', () => {
    expect(parts('```\n> One\n- Two\nThree')).toEqual(['p: ```', 'blockquote: One', 'ul: Two', 'p: Three'])
    expect(parts('> ```\n> make\nTwo')).toEqual(['blockquote: ```\nmake', 'p: Two'])
    expect(parts('> ```\n\n```\nmake\n```')).toEqual(['blockquote: ```', 'div: ', 'pre: make'])
    expect(parts('````\nOne\n\n```\nmake\n```')).toEqual(['p: ````\nOne', 'div: ', 'pre: make'])
    expect(parts('```\nmake\n```\n```\nTwo')).toEqual(['pre: make', 'p: ```\nTwo'])
    expect(parts('```\nmake\n```\nTwo\n```')).toEqual(['pre: make', 'p: Two', 'p: ```'])
  })

  it('draws a message of 20,000 fences that nothing closes within 2 seconds', () => {
    const start = performance.now()
    const html = messageHtml('```a\n'.repeat(20000))
    expect({ fences: html.split('```a').length - 1, within: performance.now() - start < 2000 }).toEqual({ fences: 20000, within: true })
  })

  it('takes four spaces for code under a blank line and at the start, and under words for spaces', () => {
    expect(parts('    make')).toEqual(['pre: make'])
    expect(parts('> One\n\n    make')).toEqual(['blockquote: One', 'div: ', 'pre: make'])
    expect(parts('> One\n    Two')).toEqual(['blockquote: One', 'p:     Two'])
    expect(parts('- One\n    Two')).toEqual(['ul: One', 'p:     Two'])
  })

  it('draws a number as it was typed, its zeros and its bracket kept, wherever the browser would draw another', () => {
    expect(numbers('01. Intro\n02. Bond\n3. Three')).toEqual(['01.', '02.', '3.'])
    expect(numbers('007. Bond')).toEqual(['007.'])
    expect(numbers('1) Yes\n2) No\n\n0. None\n1. One')).toEqual(['1)', '2)', '0.', '1.'])
    expect(said('1. Yes\n2. No\n\nThen:\n5. Five\n6. Six').querySelector('[data-number]')).toBeNull()
  })

  it('draws the numbers of one list in one way, all by the browser or all as they were typed, so that they line up in any browser', () => {
    const own = (text: string) => [...said(text).querySelectorAll('ol')].map((list) => [...list.children].map((item) => item.matches('.typed-number[data-number]')))
    expect(own('1. One\n2. Two\n3. Three')).toEqual([[false, false, false]])
    expect(own('1. One\n2. Two\n5. Five')).toEqual([[true, true, true]])
    expect(own('1. One\n   1. In\n   1. Side\n2. Two')).toEqual([[false, false], [true, true]])
  })

  it('makes no link of one with no words, or of one that leads nowhere, and leaves both as they were typed', () => {
    for (const text of ['handlers[0]()', 'if (at[i]( ))', '[](https://a.com/a/path)', '[ ](https://a.com/)', '![0]()', '**call[0]()** and `b[1]()`']) expect(said(text).textContent!.replace(/\n$/, ''), text).toBe(text.replace(/\*\*|`/g, ''))
    for (const text of ['handlers[0]()', '![0]()']) expect(said(text).querySelector('a, [class]'), text).toBeNull()
    expect([...said('[](https://a.com/a/path)').querySelectorAll('a')].map((link) => [link.textContent, link.getAttribute('href')])).toEqual([['https://a.com/a/path', 'https://a.com/a/path']])
    expect(said('[a](https://a.com/())').querySelector('a')?.getAttribute('href')).toBe('https://a.com/()')
  })

  it('leaves two fences with nothing between them as they were typed', () => {
    for (const text of ['```\n```', '~~~\n\n~~~', 'One\n```\n```\nTwo']) expect(lines(text).join('\n'), text).toBe(text)
    expect(lines('> ```\n> ```')).toEqual(['```', '```'])
    expect(said('~~~\n\n~~~').querySelector('div')?.textContent).toBe('\n')
  })

  it('leaves a * inside a word or a sum as it was typed, as a _ is, and reads one at a word’s edge', () => {
    for (const text of ['5*3 and 4*2', '2*3*4', '2**3 and 4**2', 'a*b*c', 'f(*args, **more)', '5*(3+2)*4', 'snake_case_name']) {
      expect(said(text).textContent, text).toBe(`${text}\n`)
      expect(said(text).querySelector('em, strong'), text).toBeNull()
    }
    expect([...said('*one*, (**two**) and "*three*": ***four***!').querySelectorAll('em')].map((each) => each.textContent)).toEqual(['one', 'three', 'four'])
    expect(said('a~~b~~c').querySelector('s')?.textContent).toBe('b')
  })

  it('leaves marks with no words between them as they were typed', () => {
    for (const text of ['*_*', '_*_', '(*_*)', '*.*', '**/*.ts and *.*', '***_***', '~~.~~', '**-**', 'rm *.*, then *-*']) {
      expect(said(text).textContent, text).toBe(`${text}\n`)
      expect(said(text).querySelector('em, strong, s'), text).toBeNull()
    }
    expect(said('**1** *é* *\u{1F600}* *`-`* **[-](https://a.com)** *_ a _*').querySelectorAll('strong, em').length).toBe(6)
    expect(said('**bold *-* bold**').innerHTML).toBe('<p><strong>bold *-* bold</strong></p>\n')
  })

  it('knows one list’s mark wherever it looks for one: at the start, under words, in a list that goes on, and alone', () => {
    for (const [mark, is] of [['*', true], ['+', true], ['-', true], ['1.', true], ['1)', true], ['012345678.', true], ['1234567890.', false], ['•', false], ['–', false], ['a.', false], ['1:', false], ['1', false]] as const) {
      expect(said(`${mark} a`).querySelectorAll('li').length, mark).toBe(is ? 1 : 0)
      expect(said(`x\n${mark} a`).querySelectorAll('li').length, mark).toBe(is ? 1 : 0)
      expect(said(`- x\n  ${mark} a`).querySelectorAll('li li').length, mark).toBe(is ? 1 : 0)
      expect(said(`> ${mark}`).querySelector('blockquote') === null, mark).toBe(is)
    }
  })

  it('changes nothing of a reply, which draws each of these as it did', () => {
    expect(replyTiles('One\n---', true)).toEqual(['<p><strong>One</strong></p>\n'])
    expect(replyTiles('5*3 and 4*2, *_*', true)).toEqual(['<p>5<em>3 and 4</em>2, <em>_</em></p>\n'])
    expect(rendered('- One\n\n1. Yes\n3. No').querySelector('[data-number], [class]')).toBeNull()
    expect(items('- One\nTwo')).toEqual([['div: One Two']])
    expect([...rendered('> One\nTwo\n\n>.<').children].map((block) => `${block.localName}: ${block.textContent!.trim()}`)).toEqual(['blockquote: One\nTwo', 'blockquote: .<'])
    expect(rendered('\\*One\\* &amp; https://example.com/my%20plan.pdf').textContent?.trim()).toBe('*One* & https://example.com/my plan.pdf')
    expect(rendered('| a |\n|---|\n| 1 |').querySelector('table')).not.toBeNull()
  })
})

// A document, whole, as the reader draws it.
const drawn = (text: string) => element(documentHtml(text))

describe('a document’s Markdown, in the reader', () => {
  it('draws each heading at the level it is written at, under its name', () => {
    const levels = [...drawn('# One\n\n## Two\n\n##### Five').querySelectorAll('[id]')].map((heading) => [heading.tagName, heading.id.slice(HEADING_ID.length)])
    expect(levels).toEqual([['H1', 'one'], ['H2', 'two'], ['H5', 'five']])
  })

  it('draws a relative link as its words, and no link, its words’ own marks kept', () => {
    const box = drawn('See [the notes](./notes.md), [**the plan**](plan/week.md?v=2#friday) and [the list][list].\n\n[list]: ../list.txt')
    expect(box.querySelector('a')).toBeNull()
    expect(box.textContent?.trim()).toBe('See the notes, the plan and the list.')
    expect(box.querySelector('strong')?.textContent).toBe('the plan')
  })

  it('makes a link to a heading of the document a link within the page to that heading, and draws one to a heading it lacks as its words', () => {
    const box = drawn('Go to [Friday](#friday), [the café](#Le-Café), [Friday again](#friday-1) or [Sunday](#sunday).\n\n## Friday\n\n## Le café\n\n## Friday')
    expect([...box.querySelectorAll('a')].map((link) => [link.textContent, link.getAttribute('href'), link.getAttribute('target')])).toEqual([
      ['Friday', `#${HEADING_ID}friday`, null],
      ['the café', `#${HEADING_ID}le-café`, null],
      ['Friday again', `#${HEADING_ID}friday-1`, null],
    ])
    expect(box.textContent).toContain('or Sunday.')
    expect([...box.querySelectorAll('h2')].map((heading) => [heading.id, heading.getAttribute('tabindex')])).toEqual([
      [`${HEADING_ID}friday`, '-1'],
      [`${HEADING_ID}le-café`, '-1'],
      [`${HEADING_ID}friday-1`, '-1'],
    ])
  })

  it('numbers a repeated name from the last number it took, past any name a heading has taken itself, as GitHub does', () => {
    const ids = [...drawn('# a\n\n# a\n\n# a-1\n\n# a\n\n# a-2\n\n# b\n\n# a').querySelectorAll('h1')].map((heading) => heading.id.slice(HEADING_ID.length))
    expect(ids).toEqual(['a', 'a-1', 'a-1-1', 'a-2', 'a-2-1', 'b', 'a-3'])
  })

  it('draws a document at the limit made of one heading repeated in a time that grows with its length, within 2 seconds', () => {
    const text = '# a\n'.repeat(MOST_DRAWN / 4)
    const start = performance.now()
    const html = documentHtml(text)
    const took = performance.now() - start
    expect({ last: html.includes(`id="${HEADING_ID}a-${MOST_DRAWN / 4 - 1}"`), within: took < 2000 }).toEqual({ last: true, within: true })
  })

  it('names a heading as GitHub does, from its words and its code, with no mark but a hyphen', () => {
    expect(slugOf('Trains & `fares`, 2026!')).toBe('trains--fares-2026')
    expect(drawn('# Trains & `fares`, 2026!').querySelector('h1')?.id).toBe(`${HEADING_ID}trains--fares-2026`)
    expect(drawn('# !!!').querySelector('h1')?.hasAttribute('id')).toBe(false)
  })

  it('draws a relative picture as a reply draws a picture it does not load, its words in a span of the class italic, and no link, and loads nothing', () => {
    const box = drawn('Before ![the route, drawn](./route.png) after.')
    expect({ found: box.querySelector('img, a'), words: box.textContent?.trim(), span: [box.querySelector('span')?.className, box.querySelector('span')?.textContent] }).toEqual({
      found: null,
      words: 'Before Image: the route, drawn after.',
      span: ['italic', 'Image: the route, drawn'],
    })
    expect(documentHtml('![the route](./route.png)')).toBe('<p><span class="italic">Image: the route</span></p>\n')
  })

  it('draws an absolute link, a remote picture, an address of any other scheme and raw HTML exactly as a reply is drawn', () => {
    for (const text of [
      'Book at [Trenitalia](https://www.trenitalia.com/) or <mailto:help@example.net>.',
      '![a cat](https://example.com/cat.png)',
      '![dot](data:image/png;base64,iVBORw0KGgo=)',
      '[click](javascript:alert(1)) and <javascript:alert(1)> and [x](//example.com/a) and [y]()',
      'Hello <script>window.ran = true</script> <img src=x onerror="window.ran = true"> <a href="./x">x</a>',
    ]) {
      expect(documentHtml(text)).toBe(replyTiles(text, true).join(''))
    }
  })

  it('gives no element a style, and puts a table in a box of its own', () => {
    const box = drawn('| a | b |\n|:-:|--:|\n| 1 | 2 |')
    expect(attributes(box)).not.toContain('style')
    expect(box.querySelector('[data-testid=document-table] > table')).not.toBeNull()
    expect(box.querySelector('th')?.className).toBe('text-center')
  })

  it('keeps every block whole, with no tile, and draws its rules', () => {
    const box = drawn('# Plan\n\nA line.\n\n---\n\n- One\n\n```\ncode\n```\n\n> said')
    expect([...box.children].map((block) => block.localName)).toEqual(['h1', 'p', 'hr', 'ul', 'pre', 'blockquote'])
  })
})
