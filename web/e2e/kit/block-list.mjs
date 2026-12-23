// The kit's block of a list, kit/pages/block-list.vue, driven by e2e/kit.mjs
// in each of its modes: its rows' room, their hairlines and their words, by
// block-look.mjs; the order of a row's lines, 2 apart; the place of a
// picture, with it and without; and the list as Chrome's accessibility tree
// has it.
import { fileURLToPath } from 'node:url'
import { blocksLook, wordsLook } from './block-look.mjs'

export const fixtures = {
  files: {
    '/api/outputs/block-picture.svg': { type: 'image/svg+xml', path: fileURLToPath(new URL('./block-picture.svg', import.meta.url)) },
  },
}

export default async function blockList(kit) {
  const { page, check, state } = kit
  for (const each of ['block-list-titles', 'block-list-facts', 'block-list-notes', 'block-list-pictures', 'block-list-long']) {
    const problems = [...await page.$eval(state(each), blocksLook), ...await page.$eval(state(each), wordsLook), ...await page.$eval(state(each), rowsLook)]
    check(`${each}: each row the card's width and 44 tall at the least, padded 12 by 16 and split from the next by a hairline, its title over its note in the text's colour and its facts in grey, 2 apart`, problems.length === 0, problems.join(' | '))
  }
  const pictures = await page.$eval(state('block-list-pictures'), picturesLook)
  check('block-list-pictures: a picture 40 square at its row\'s start, cut to fill it, its corners small, its words 12 after it; its place the same, the muted ground alone, where it cannot be loaded; and none in a row without one', pictures.length === 0, pictures.join(' | '))
  const named = JSON.stringify(await page.accessibility.snapshot({ root: await page.$(`${state('block-list-pictures')} [data-slot=block-list]`), interestingOnly: false }))
  check('block-list-pictures: no picture is in the accessibility tree', !/"role":"(image|img|graphics-[a-z]+)"/i.test(named) && named.includes('Another thing'), named.slice(0, 400))
  const list = await page.accessibility.snapshot({ root: await page.$(`${state('block-list-facts')} [data-slot=block-list]`), interestingOnly: false })
  const items = list?.children?.filter((child) => child.role === 'listitem').length
  check('block-list-facts: a list of three items', list?.role === 'list' && items === 3, JSON.stringify({ role: list?.role, items }))
}

// Runs in the page, on a list's state: each row's height, and its lines in
// their order, each 2 below the one before.
function rowsLook(root) {
  const problems = []
  for (const [at, row] of [...root.querySelectorAll('[data-slot=item-link]')].entries()) {
    const height = row.getBoundingClientRect().height
    if (height < 43.5) problems.push(`row ${at + 1} ${height} tall`)
    const lines = [...row.querySelector('[data-slot=item-content]').children]
    const order = lines.map((line) => line.dataset.slot).join(' ')
    if (!/^item-title( item-text)?( item-description)?$/.test(order)) problems.push(`row ${at + 1} holds ${order}`)
    lines.slice(1).forEach((line, index) => {
      const gap = line.getBoundingClientRect().top - lines[index].getBoundingClientRect().bottom
      if (Math.abs(gap - 2) > 0.5) problems.push(`row ${at + 1}'s ${line.dataset.slot} ${gap} below`)
    })
  }
  return problems
}

// Runs in the page, on the list whose first item has a picture, whose
// second has one that cannot be loaded, and whose third has none: each
// picture's place, and where its row's words begin.
function picturesLook(root) {
  const { colour, themed } = window.e2e
  const problems = []
  const rows = [...root.querySelectorAll('[data-slot=item-link]')]
  const loaded = rows.map((row) => row.querySelector('img')?.naturalWidth ?? null)
  if (!(loaded[0] > 0) || loaded[1] !== null || loaded[2] !== null) problems.push(`its pictures as loaded ${JSON.stringify(loaded)}`)
  for (const [at, row] of rows.entries()) {
    const start = row.getBoundingClientRect().left + 16
    const words = row.querySelector('[data-slot=item-content]').getBoundingClientRect().left
    const place = row.querySelector('[data-slot=block-picture]')
    if (!place) {
      if (at !== 2) problems.push(`row ${at + 1} has no place for its picture`)
      if (Math.abs(words - start) > 0.5) problems.push(`row ${at + 1}'s words from ${words}, its room from ${start}`)
      continue
    }
    const box = place.getBoundingClientRect()
    const picture = place.querySelector('img')
    const style = getComputedStyle(place)
    if (Math.abs(box.left - start) > 0.5 || Math.abs(box.width - 40) > 0.5 || Math.abs(box.height - 40) > 0.5) problems.push(`row ${at + 1}'s picture ${box.width} by ${box.height} from ${box.left}, its room from ${start}`)
    if (picture && (Math.abs(picture.clientWidth - 40) > 0.5 || Math.abs(picture.clientHeight - 40) > 0.5 || getComputedStyle(picture).objectFit !== 'cover')) problems.push(`the picture ${picture.clientWidth} by ${picture.clientHeight} in its place`)
    if (Math.abs(words - box.right - 12) > 0.5) problems.push(`row ${at + 1}'s words ${words - box.right} after its picture`)
    if (style.borderRadius !== themed('border-radius', '--radius-sm') || style.overflow !== 'hidden' || style.backgroundColor !== colour('muted')) problems.push(`row ${at + 1}'s place ${style.borderRadius} ${style.overflow} ${style.backgroundColor}`)
  }
  return problems
}
