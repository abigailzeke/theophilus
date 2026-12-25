// The kit's block of questions as jsdom sees it, which lays nothing out: where
// its words are drawn is a stand-in's (line-boxes.ts). In a place that tells
// what of it is in the open, a question takes a press while a line of its words
// can be read there, and none while none can: a third of the height of that
// line's letters, at the least, is between the two heights the place tells, in
// text of any size. It is read again each time the place tells it, and a key it
// takes wherever it stands. In a place that tells nothing, as a tile, it takes
// every press. How it looks, and a real press on each part of its row, are held
// in a browser, by e2e/kit/block-questions.mjs and panel-dialog.mjs.

import { defineComponent, h, nextTick, provide, shallowRef } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'
import { BlockQuestions, OPEN_PART, type BlockQuestion, type OpenPart } from '../../src/components/ui/block'
import { classes, mount } from './kit-mount'
import { lineBoxes } from './line-boxes'

// The height of a line, and where in one its letters begin and end.
const LINE = 20
const [FROM, TO] = [4.4, 15.2]
const OPEN: OpenPart = { top: 100, bottom: 500 }

let made: Awaited<ReturnType<typeof mount>> | null = null
let boxes: ReturnType<typeof lineBoxes> | null = null
afterEach(() => {
  made?.unmount()
  boxes?.end()
  made = boxes = null
})

const asked = (number: number, given: Partial<BlockQuestion> = {}): BlockQuestion => ({ number, says: 'To answer:', question: `Question ${number}`, reply: `Reply ${number}`, ...given })

// The block in a place that tells `open`, or in one that has no way to where
// that is left out, its words drawn by `tops`, each line's top by its words.
async function drawn(items: BlockQuestion[], tops: Record<string, number>, open?: OpenPart | null, height = LINE) {
  made?.unmount()
  boxes?.end()
  boxes = lineBoxes((words) => (words in tops ? [tops[words], height] : undefined))
  const told = shallowRef<OpenPart | null>(null)
  const said: number[] = []
  const Place = defineComponent(() => {
    if (open !== undefined) provide(OPEN_PART, told)
    return () => h(BlockQuestions, { items, onReply: (number: number) => said.push(number) })
  })
  made = await mount(() => h(Place))
  const { root } = made
  const tell = async (next: OpenPart | null) => {
    told.value = next && { ...next }
    await nextTick()
  }
  if (open) await tell(open)
  const controls = () => [...root.querySelectorAll<HTMLElement>('ol button')]
  // The questions that take a press, by their places.
  const taking = () => controls().flatMap((control, at) => (classes(control).includes('pointer-events-none') ? [] : [at + 1]))
  return { tops, said, tell, controls, taking }
}

describe('a question in a place that tells what of it is in the open', () => {
  it('takes a press while a third of the height of a line’s letters is between the two heights, and none by any less, at either edge, in text of any size', async () => {
    for (const size of [1, 1.5, 2]) {
      const third = (size * (TO - FROM)) / 3
      const head = OPEN.top + third - size * TO
      const foot = OPEN.bottom - third - size * FROM
      const { taking } = await drawn([1, 2, 3, 4, 5].map((number) => asked(number)), { 'Question 1': head - 0.1, 'Question 2': head + 0.1, 'Question 3': 300, 'Question 4': foot - 0.1, 'Question 5': foot + 0.1 }, OPEN, size * LINE)
      expect([size, taking()]).toEqual([size, [2, 3, 4]])
    }
  })

  it('goes by each line of its words, what is suggested and its file’s name among them, and by none that is heard alone', async () => {
    const [over, under] = [OPEN.top - LINE, OPEN.top]
    const suggestion = { by: 'Lark suggests:', words: 'A suggestion', stop: '.' }
    const items = [asked(1, { suggestion }), asked(2, { file: 'a-file.md' }), asked(3), asked(4, { state: 'quoted', stands: 'In your message' })]
    const { taking } = await drawn(items, { 'Question 1': over, 'A suggestion': under, 'Question 2': over, 'a-file.md': under, 'Question 3': over, 'To answer:': under, 'Question 4': over, 'In your message': under }, OPEN)
    expect(taking()).toEqual([1, 2, 4])
  })

  it('is read again each time that it is told, where its words are by then', async () => {
    const { tops, tell, taking } = await drawn([asked(1), asked(2)], { 'Question 1': 200, 'Question 2': 600 }, OPEN)
    const found = [taking()]
    for (const by of [150, 250, -400]) {
      for (const words of Object.keys(tops)) tops[words] -= by
      await tell(OPEN)
      found.push(taking())
    }
    expect(found).toEqual([[1], [2], [2], [1]])
    await tell({ top: 0, bottom: 1000 })
    expect(taking()).toEqual([1, 2])
    // And where nothing is covered any more, all of them.
    await tell({ top: 0, bottom: 0 })
    expect(taking()).toEqual([])
    await tell(null)
    expect(taking()).toEqual([1, 2])
  })

  it('takes a key wherever it stands', async () => {
    const { said, taking, controls } = await drawn([asked(1)], { 'Question 1': 0 }, OPEN)
    expect(taking()).toEqual([])
    // As a browser gives a key on a control: a click that no press is part of.
    controls()[0].click()
    expect(said).toEqual([1])
  })
})

describe('a question in a place that tells nothing', () => {
  it('takes every press, before that place has been measured and where it has no way to tell', async () => {
    for (const open of [null, undefined]) {
      const { taking } = await drawn([asked(1), asked(2)], { 'Question 1': -100, 'Question 2': 5000 }, open)
      expect(taking()).toEqual([1, 2])
    }
  })
})
