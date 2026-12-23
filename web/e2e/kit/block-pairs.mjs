// The kit's block of pairs, kit/pages/block-pairs.vue, driven by
// e2e/kit.mjs in each of its modes: its room, its words and where each name
// and value stands, by block-look.mjs; and a value too long for its line on
// one of its own.
import { blocksLook, endsLook, wordsLook } from './block-look.mjs'

export default async function blockPairs(kit) {
  const { page, check, state } = kit
  for (const each of ['block-pairs-one', 'block-pairs-two', 'block-pairs-long']) {
    const problems = [...await page.$eval(state(each), blocksLook), ...await page.$eval(state(each), wordsLook), ...await page.$eval(state(each), endsLook)]
    check(`${each}: a group of its card, padded 12 by 16, each name in grey at its line's start and its value in the text's colour at its end`, problems.length === 0, problems.join(' | '))
  }
  const below = await page.$eval(state('block-pairs-long'), (root) => {
    const [name, value] = [root.querySelector('dt'), root.querySelector('dd')]
    return value.getBoundingClientRect().top >= name.getBoundingClientRect().bottom - 0.5
  })
  check('block-pairs-long: a value too long for the line of its name stands on one of its own', below)
}
