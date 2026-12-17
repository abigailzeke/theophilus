import { describe, expect, it } from 'vitest'
import { renderMarkdown } from '../../src/lib/markdown'

// A reply rendered into a fresh element, as the App puts it on the page.
function rendered(text: string): HTMLElement {
  const box = document.createElement('div')
  box.innerHTML = renderMarkdown(text)
  return box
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
    expect(box.querySelector('th')?.className).toBe('align-center')
  })
})
