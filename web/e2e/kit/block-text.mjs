// The kit's block of text, kit/pages/block-text.vue, driven by e2e/kit.mjs
// in each of its modes: its room and its words, by block-look.mjs.
import { blocksLook, wordsLook } from './block-look.mjs'

export default async function blockText(kit) {
  const { page, check, state } = kit
  for (const each of ['block-text-line', 'block-text-two', 'block-text-long']) {
    const problems = [...await page.$eval(state(each), blocksLook), ...await page.$eval(state(each), wordsLook)]
    check(`${each}: a group of its card, padded 12 by 16 and split from the next by a hairline, its words small in the text's colour`, problems.length === 0, problems.join(' | '))
  }
}
