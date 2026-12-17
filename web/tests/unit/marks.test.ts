// The marks, as Direction A draws them: a hidden or foreign character and a
// line feed as a small monospace pill on the mark's yellow (VisibleText); a
// mark of Theophilus's as an outlined pill in the App's face (WordsText);
// and a cut said in that face (LogText).

import { createApp, h } from 'vue'
import { describe, expect, it } from 'vitest'
import LogText from '../../src/components/LogText'
import VisibleText from '../../src/components/VisibleText'
import WordsText from '../../src/components/WordsText'
import { W } from '../../src/lib/words'

function drawn(render: () => ReturnType<typeof h>) {
  const root = document.createElement('div')
  document.body.append(root)
  const app = createApp({ render })
  app.mount(root)
  return { root, app }
}

const PILL = ['mx-px', 'px-0.75', 'rounded-xs', 'bg-mark', 'text-mark-foreground', 'font-mono', 'text-[0.75em]', 'leading-normal', 'font-semibold', 'whitespace-nowrap']
const classes = (element: Element | null) => element?.className.split(/\s+/) ?? []

describe('the marks', () => {
  it('draws a hidden character, a foreign one and a line feed as pills on the mark’s yellow, in isolated text', () => {
    const { root, app } = drawn(() => h(VisibleText, { text: 'a‮bаc\nd', ascii: true }))
    const at = (testid: string) => root.querySelector(`[data-testid=${testid}]`)
    const seen = {
      text: [at('visible-text')?.localName, classes(at('visible-text'))],
      hidden: [at('mark-hidden')?.textContent, classes(at('mark-hidden'))],
      foreign: [at('foreign-char')?.textContent, at('foreign-code')?.textContent, classes(at('mark-foreign'))],
      newline: [at('mark-newline')?.textContent, classes(at('mark-newline')), at('mark-newline')?.nextElementSibling?.localName],
      outlined: [...root.querySelectorAll('[data-testid^=mark-]')].some((mark) => mark.className.includes('outline')),
    }
    app.unmount()
    expect(seen.text).toEqual(['span', ['[unicode-bidi:isolate]']])
    expect(seen.hidden).toEqual(['U+202E', expect.arrayContaining(['inline-block', ...PILL])])
    expect(seen.foreign).toEqual(['а', 'U+0430', expect.arrayContaining(['inline-flex', 'items-baseline', 'gap-1', ...PILL])])
    expect(seen.newline).toEqual(['↵', expect.arrayContaining(['inline-block', ...PILL]), 'br'])
    // The old red edge is gone: a's mark is the yellow alone.
    expect(seen.outlined).toBe(false)
  })

  it('draws a mark of Theophilus’s as an outlined pill in the App’s face, its label for screen readers alone, and a subject as code', () => {
    const { root, app } = drawn(() => h(WordsText, { words: [{ text: 'run ' }, { subject: 'cat notes' }, { mark: 'hidden' }] }))
    const mark = root.querySelector('[data-testid=theo-mark]')
    const seen = {
      root: root.querySelector('[data-testid=words-text]')?.localName,
      mark: classes(mark),
      label: [mark?.firstElementChild?.textContent, classes(mark?.firstElementChild ?? null)],
      words: mark?.lastChild?.textContent,
      subject: [root.querySelector('[data-testid=subject]')?.localName, root.querySelector('[data-testid=subject]')?.className.split(/\s+/), root.querySelector('[data-testid=subject] [data-testid=visible-text]') !== null],
    }
    app.unmount()
    expect(seen.root).toBe('span')
    expect(seen.mark).toEqual(expect.arrayContaining(['inline-block', 'mx-px', 'px-1', 'rounded-full', 'border', 'border-input', 'font-sans', 'text-[0.8em]', 'italic', 'text-muted-foreground', 'whitespace-nowrap']))
    expect(seen.label).toEqual([W.log.markSays, ['sr-only']])
    expect(seen.words).toBe('hidden')
    expect(seen.subject).toEqual(['code', expect.arrayContaining(['rounded-xs', 'border', 'border-border-subtle', 'bg-sunken', 'px-1', 'font-mono', 'text-[0.9em]', 'wrap-anywhere']), true])
    expect(seen.subject[1]).not.toContain('subject')
  })

  it('says a cut in the App’s face, in grey, beside the text it cut', () => {
    const { root, app } = drawn(() => h(LogText, { text: 'x'.repeat(5000) }))
    const said = root.querySelector('[data-testid=log-said]')
    const seen = { root: root.querySelector('[data-testid=log-text]')?.localName, said: [said?.textContent?.trim().startsWith('(showing'), classes(said)] }
    app.unmount()
    expect(seen.root).toBe('span')
    expect(seen.said).toEqual([true, ['font-sans', 'text-muted-foreground', 'italic']])
  })
})
