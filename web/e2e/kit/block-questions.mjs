// The kit's block of questions, kit/pages/block-questions.vue, driven by
// e2e/kit.mjs in each of its modes: its rows' room and their hairlines, by
// block-look.mjs; a row's mark, its words and what stands at its end; a
// question and what is under it whole, however long; that nothing in
// it takes the keyboard; and the list as Chrome's accessibility tree has it.
import { fileURLToPath } from 'node:url'
import { blocksLook, wordsLook } from './block-look.mjs'

export const fixtures = {
  files: {
    '/api/outputs/block-picture.svg': { type: 'image/svg+xml', path: fileURLToPath(new URL('./block-picture.svg', import.meta.url)) },
  },
}

export default async function blockQuestions(kit) {
  const { page, check, state } = kit
  for (const each of ['asks', 'bare', 'pictures', 'long'].map((name) => `block-questions-${name}`)) {
    const problems = [...await page.$eval(state(each), blocksLook), ...await page.$eval(state(each), wordsLook), ...await page.$eval(state(each), rowsLook)]
    check(`${each}: each row the card's width and 44 tall at the least, padded 12 by 16 and split from the next by a hairline: its mark 20 square in grey at its start, its question 12 after it and each line under that 2 below the one before, its file\'s name the last of them, and at its end its picture, 40 square, and the room of 16 kept after it`, problems.length === 0, problems.join(' | '))
  }
  const suggested = await page.$eval(state('block-questions-asks'), suggestionLook)
  check('block-questions-asks: whose suggestion it is in grey, the suggestion in the text\'s colour, and its stop and its reason in grey, on one line where there is room', suggested.length === 0, suggested.join(' | '))
  const alone = await page.$eval(state('block-questions-asks'), reasonLook)
  check('block-questions-asks: a reason with no suggestion, whose it is and the reason, all of it in grey, on one line where there is room, with the file\'s name under it', alone.length === 0, alone.join(' | '))
  const long = await page.$eval(state('block-questions-long'), longLook)
  check('block-questions-long: a question as long as a line may be is drawn whole, past three lines on a phone, and nothing under one is cut', long.length === 0, long.join(' | '))
  const pressed = await page.$$eval(`${kit.section} [data-slot=block-questions] *`, (all) => all.filter((each) => each.tabIndex >= 0 || getComputedStyle(each).cursor === 'pointer').map((each) => each.outerHTML.slice(0, 80)))
  check('nothing in a question takes the keyboard or the look of a control', pressed.length === 0, pressed.join(' | '))
  const list = await page.accessibility.snapshot({ root: await page.$(`${state('block-questions-pictures')} [data-slot=block-questions]`), interestingOnly: false })
  const rows = (list?.children ?? []).filter((child) => child.role === 'listitem').map(wordsOf)
  const heard = ['To review: A question? Somebody suggests: A suggestion. Its reason, which is a sentence. a-map.png', 'To review: A question? a-picture.png', 'To comment on: A question? a-file.md']
  check('block-questions-pictures: a list of three, each heard as what it asks for, its question, what is suggested and its file\'s name, with no picture and no mark', list?.role === 'list' && JSON.stringify(rows) === JSON.stringify(heard) && !/"role":"(image|img|graphics-[a-z]+)"/i.test(JSON.stringify(list)), JSON.stringify({ role: list?.role, rows }))
}

// The words of a part of the accessibility tree, in their order.
function wordsOf(node) {
  const words = (each) => (each.role === 'StaticText' ? [each.name.trim()] : (each.children ?? []).flatMap(words))
  return words(node).filter(Boolean).join(' ').replace(/ \./g, '.').replace(/\s+/g, ' ')
}

// Runs in the page, on a state of the block: each row's parts, by the boxes
// drawn.
function rowsLook(root) {
  const { colour, themed } = window.e2e
  const problems = []
  const near = (found, meant) => Math.abs(found - meant) <= 0.5
  for (const [at, row] of [...root.querySelectorAll('[data-slot=item-link]')].entries()) {
    const said = (what) => problems.push(`row ${at + 1}: ${what}`)
    const box = row.getBoundingClientRect()
    if (box.height < 43.5) said(`${box.height} tall`)
    const [mark, content, picture, room] = ['block-asks', 'item-content', 'block-picture', 'block-room'].map((slot) => row.querySelector(`[data-slot=${slot}]`))
    const [marked, words] = [mark.getBoundingClientRect(), content.getBoundingClientRect()]
    if (!near(marked.left, box.left + 16) || !near(marked.top, box.top + 12) || !near(marked.width, 20) || !near(marked.height, 20) || getComputedStyle(mark).color !== colour('muted-foreground')) said(`its mark ${marked.width} by ${marked.height} from ${marked.left - box.left}, ${marked.top - box.top} in ${getComputedStyle(mark).color}`)
    if (!near(words.left, marked.right + 12) || !near(words.top, box.top + 12)) said(`its words from ${words.left - marked.right} after its mark, ${words.top - box.top} down`)
    const kept = room.getBoundingClientRect()
    if (!near(kept.width, 16) || !near(kept.right, box.right - 16)) said(`its room ${kept.width} to ${box.right - kept.right} from its end`)
    const before = picture ? picture.getBoundingClientRect() : words
    if (!near(kept.left, before.right + 12)) said(`its room ${kept.left - before.right} after what is before it`)
    if (picture) {
      const style = getComputedStyle(picture)
      if (!near(before.width, 40) || !near(before.height, 40) || !near(before.top, box.top + 12) || !near(before.left, words.right + 12)) said(`its picture ${before.width} by ${before.height} from ${before.left - words.right} after its words, ${before.top - box.top} down`)
      if (style.borderRadius !== themed('border-radius', '--radius-sm') || style.overflow !== 'hidden' || style.backgroundColor !== colour('muted')) said(`its picture's place ${style.borderRadius} ${style.overflow} ${style.backgroundColor}`)
    }
    const heard = content.querySelector('.sr-only')
    if (heard?.offsetParent?.closest('[data-slot=item]') !== row.closest('[data-slot=item]')) said(`the words of its mark are placed by ${heard?.offsetParent?.localName ?? 'nothing'}, outside its row`)
    const [question, ...under] = [...content.children].filter((line) => getComputedStyle(line).position !== 'absolute')
    if (question.dataset.slot !== 'item-title' || under.some((line) => line.dataset.slot !== 'item-description') || under.length > 2) said(`it holds ${[...content.children].map((line) => line.dataset.slot ?? line.localName).join(' ')}`)
    if (!near(question.getBoundingClientRect().left, words.left)) said(`its question from ${question.getBoundingClientRect().left - words.left}`)
    for (const [at, line] of under.entries()) {
      const gap = line.getBoundingClientRect().top - (under[at - 1] ?? question).getBoundingClientRect().bottom
      if (!near(gap, 2)) said(`line ${at + 1} under its question ${gap} below what is before it`)
    }
    // A suggestion is the first of them, and a file's name the last.
    if (under.slice(1).some((line) => line.querySelector('bdi.text-foreground') || line.children.length !== 1)) said(`under its question ${under.map((line) => line.textContent.trim()).join(' | ')}`)
  }
  return problems
}

// Runs in the page, on the state whose first question has a suggestion and
// a reason.
function suggestionLook(root) {
  const { colour } = window.e2e
  const problems = []
  const [line] = root.querySelectorAll('[data-slot=item-description]')
  const [words, why] = line.querySelectorAll('bdi')
  const [ink, grey] = [colour('foreground'), colour('muted-foreground')]
  const found = [line, words, why].map((each) => getComputedStyle(each).color)
  if (JSON.stringify(found) !== JSON.stringify([grey, ink, grey])) problems.push(`in ${found.join(', ')}`)
  const said = line.textContent.trim()
  if (said !== 'Somebody suggests: A suggestion. Its reason, which is a sentence.') problems.push(said)
  if (window.innerWidth > 600 && line.getClientRects()[0].height > 20.5) problems.push(`${line.getClientRects()[0].height} tall`)
  return problems
}

// Runs in the page, on the same state, whose last question has a reason and
// no suggestion.
function reasonLook(root) {
  const { colour } = window.e2e
  const [line, file, ...more] = [...root.querySelectorAll('[data-slot=item]')].at(-1).querySelectorAll('[data-slot=item-description]')
  const problems = more.length || !file ? [`${more.length + 1} lines more`] : []
  const grey = colour('muted-foreground')
  const found = [line, ...line.querySelectorAll('bdi')].map((each) => getComputedStyle(each).color)
  if (JSON.stringify(found) !== JSON.stringify([grey, grey])) problems.push(`in ${found.join(', ')}`)
  const said = [line, file].map((each) => each?.textContent.trim())
  if (JSON.stringify(said) !== JSON.stringify(['Somebody says: A reason alone, which is a sentence.', 'a-file.md'])) problems.push(said.join(' | '))
  if (window.innerWidth > 600 && line.getClientRects()[0].height > 20.5) problems.push(`${line.getClientRects()[0].height} tall`)
  return problems
}

// Runs in the page, on the state whose lines are each as long as a line may
// be: whether a question, or what is under one, is cut anywhere, by what
// holds its last word too; and that a question has the lines it needs.
function longLook(root) {
  const problems = []
  const said = [...root.querySelectorAll('[data-slot=item-title], [data-slot=item-description]')]
  for (const line of said) {
    const range = document.createRange()
    range.selectNodeContents(line)
    const [words, box] = [range.getBoundingClientRect(), line.getBoundingClientRect()]
    if (line.scrollHeight > line.clientHeight + 1 || words.bottom > box.bottom + 1 || words.right > box.right + 1 || getComputedStyle(line).webkitLineClamp !== 'none') problems.push(`cut: ${line.textContent.trim().slice(0, 40)}`)
  }
  // On a laptop its card is wide enough for fewer.
  for (const title of [...root.querySelectorAll('[data-slot=item-title]')].slice(0, 2)) if (window.innerWidth < 600 && title.getBoundingClientRect().height < 80) problems.push(`a question ${title.getBoundingClientRect().height} tall`)
  return problems
}
