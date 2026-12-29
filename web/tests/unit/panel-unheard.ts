// A panel of a tool the App has never heard of, drawn: every one of those
// made-up-panels.ts makes whose first block is of one kind, as a tile at each
// size (PanelTile) and opened (PanelDialog), with nothing written for it. Each
// kind has a test file of its own, panel-unheard-<kind>.test.ts, so that they
// run side by side and a failure names its kind; and panel-unheard.test.ts
// holds that there is one for each. A tile draws the title, how
// many things in it wait and what leads, with the failure's mark where it
// could not be read, and, where it has nothing of it to show, that it could
// not and then why, whole; and it is heard by the title and the glance's
// sentence, why among it; or, where the panel asks for rows and the tile is
// wide, it draws those rows and what the row under them says, and is heard by
// the title and how the panel stands. Its controls are the title, each
// question among its rows that waits, and the row that counts the rest, and
// no others. Opened, a panel draws its title, by which its dialog is named;
// why it could not be read, whole and once, where the glance has a failure,
// and never the tile's few words in place of that; and what leads, or the
// questions themselves where it is how many are answered that leads, or that
// it holds nothing, where it was read. Its controls are the one that asks for
// it again, where it could not be read, and the one that closes it. Neither
// has a word on it, drawn or heard, that is neither the panel's nor the App's
// joining ones. One screen draws each in its turn, as the board does when it
// is read again. How they look is held in a browser, by e2e/kit.mjs.

import { h, nextTick, shallowRef } from 'vue'
import { expect, onTestFinished } from 'vitest'
import PanelDialog from '../../src/components/PanelDialog.vue'
import PanelTile from '../../src/components/PanelTile.vue'
import { PANEL_SIZES, type HeldPanel } from '../../src/lib/dashboard'
import { glanceOf, type Glance } from '../../src/lib/glance'
import { isolated } from '../../src/lib/words'
import { drawnRuns, heldPanel } from './held-panel'
import { mount } from './kit-mount'
import { NOW, UNHEARD, cause, failed, madeUp, rowsOf, rule, strangeWords, unread, type Given } from './made-up-panels'
import { modalDialogs } from './modal-dialogs'

const OPENED = 'opened'
const AGENT = 'Lark'
// What the App says beside a panel's own words: an opened status's name, where
// a tool comes from, and what an opened panel's own controls do; and, of a
// question, what it asks for, an answer where the App does not know, whose a
// suggestion or a reason is, that it is answered, and that a press on it is a
// reply; and, of a tile's rows, what there is more of; and, of a day, how a thing
// of it stands, until when the one that leads is under way, and how many more
// there are than the panel is given.
const OPENED_ITS_OWN = ['Status', ...['Installed', 'service', 'Account', 'connector', 'Connection', 'Built', 'in', 'tool', 'Theophilus'], 'Refresh', 'Close', 'To', 'answer', AGENT, 'suggests', 'says', 'Answered', 'Waiting', 'Now', 'Done', 'is', 'are', 'not', 'shown']
const TILES_ITS_OWN = ['To', 'answer', AGENT, 'suggests', 'Answered', 'Waiting', 'Reply', 'item', 'items', 'question', 'questions', 'Now', 'Done', 'Until']

// What leads the panel, as its rule has it, in the words that must be drawn
// of it: for a time its hour, or its day where that is whole; for whoever
// wrote, the note too.
function leading(given: Given, { lead }: Glance): string[] {
  const { kind, by, title, note, text, label, name } = rule(given) as Record<string, string | null>
  const moment = (time: { day: string; hour: string | null } | null) => [time?.hour ?? time?.day ?? '']
  if (kind === 'item') return [title!, ...(by === 'who' && note ? [note] : []), ...(by === 'time' && lead.kind === 'item' ? moment(lead.time) : [])]
  if (kind === 'turn') return [title!, ...(rule(given).when ? [rule(given).when as string] : [])]
  if (kind === 'share') return [lead.kind === 'share' ? lead.says : label!]
  if (kind === 'pair') return [name!, ...(lead.kind === 'pair' ? (typeof lead.value === 'string' ? [lead.value] : moment(lead.value)) : [])]
  return [text!]
}

// The words an opened panel must draw of every question it holds: what is
// asked, and, of one not answered yet, what is suggested and why, the name
// of its file, and whose the suggestion, or the reason alone, is.
function asked({ blocks }: Given): string[] {
  const questions = (blocks as Given[]).flatMap(({ kind, items }) => (kind === 'questions' ? (items as Record<string, unknown>[]) : [])).filter(({ number, question }) => number && question)
  return questions.flatMap(({ question, suggestion, why, file_name: name, answered }) => (answered === true ? [question] : [question, suggestion, why, name, suggestion ? `${isolated(AGENT)} suggests:` : why && `${isolated(AGENT)} says:`]).filter(Boolean) as string[])
}

// What `it` takes for the panels of one kind: the test's name, how long it may
// take, and the test.
export const drawsUnheard = (kind: string): [string, { timeout: number }, () => Promise<void>] => [`a panel of a tool the App has never heard of, its first block of the kind ${kind}, is drawn as a tile at every size, and opened, in its own words and the joining words alone`, { timeout: 180_000 }, async () => {
  const dialogs = modalDialogs()
  const panel = shallowRef<HeldPanel>(heldPanel({}))
  const made = await mount(() => [
    ...PANEL_SIZES.map((size) => h('div', { 'data-as': `tile ${size}` }, h(PanelTile, { panel: { ...panel.value, size }, now: NOW, agent: AGENT, takesReplies: true }))),
    h('div', { 'data-as': OPENED }, h(PanelDialog, { panel: panel.value, now: NOW, agent: AGENT })),
  ])
  onTestFinished(() => {
    made.unmount()
    dialogs.end()
  })
  const surfaces = [...made.root.querySelectorAll<HTMLElement>('[data-as]')]
  expect(surfaces.length).toBe(4)
  const ofKind = UNHEARD.filter((each) => each.kind === kind)
  expect(ofKind.length).toBeGreaterThan(400)
  for (const each of ofKind) {
    const given = madeUp(each)
    panel.value = heldPanel(given)
    await nextTick()
    const glance = glanceOf(panel.value, NOW)
    const leads = rule(given)
    const why = failed(given) ?? ''
    const short = unread(given) ?? ''
    const inRows = rowsOf(given)
    for (const surface of surfaces) {
      const as = surface.dataset.as!
      const isOpened = as === OPENED
      const told = `${as}: ${JSON.stringify(given)}`
      const runs = drawnRuns(surface)
      const words = runs.join('\n')
      const rows = as === 'tile wide' ? inRows : null
      // How many are answered is a tile's to say; opened, each is there. So is
      // that all of a day is done, or how many more it has.
      const isCounted = / answered$/.test(String(leads.text))
      const isTallied = leads.kind === 'turn' && /^(?:All done|\d+ more items?)$/.test(String(leads.title))
      const isEmpty = leads.kind === 'nothing'
      const controls = [...surface.querySelectorAll<HTMLElement>('button, a, [tabindex]')]
      if (isOpened) {
        const [title, dialog] = [surface.querySelector('h2')!, surface.querySelector('dialog')!]
        expect([dialog.open, drawnRuns(title), dialog.getAttribute('aria-labelledby') === title.id], told).toEqual([true, [given.title], true])
        // Why it could not be read is drawn and heard, once, all told.
        expect([surface.textContent!, ...[...surface.querySelectorAll('[aria-label]')].map((each) => each.getAttribute('aria-label')!)].join('\n').split(why || '\0').length - 1, told).toBe(why ? 1 : 0)
        expect(controls.map((each) => (each === title ? 'title' : each.getAttribute('aria-label'))), told).toEqual(['title', ...(why ? [`Refresh ${isolated(given.title as string)}`] : []), 'Close'])
        expect(runs.includes('Nothing to show.'), told).toBe(isEmpty && !why)
        for (const said of asked(given)) expect(runs, told).toContain(said)
        if (isCounted) expect([asked(given).length > 0, runs.includes(String(leads.text))], told).toEqual([true, false])
      } else {
        const title = surface.querySelector('[data-testid=tile-title]')!
        expect(runs, told).toContain(given.title)
        expect(title.getAttribute('aria-label'), told).toBe([isolated(given.title as string), rows ? glance.standing : glance.sentence].filter(Boolean).join(': '))
        // How many things wait is drawn and heard, as its source counts them.
        expect([surface.querySelector('[data-testid=tile-count]')?.textContent ?? null, title.getAttribute('aria-label')!.includes(`${given.count} for you.`)], told).toEqual([given.count ? String(given.count) : null, Boolean(given.count)])
        // Why it could not be read is heard, and that it could not is drawn,
        // as the mark, and in words too where nothing of it could be loaded.
        expect(title.getAttribute('aria-label')!.split(why || '\0').length - 1, told).toBe(why ? 1 : 0)
        expect(surface.querySelectorAll('[data-testid=tile-failed]').length, told).toBe(why ? 1 : 0)
        // How old it is, drawn and heard.
        expect([surface.querySelector('[data-testid=tile-age]') !== null, / As of [^.]+\.$/.test(title.getAttribute('aria-label')!)], told).toEqual([glance.age !== null, glance.age !== null])
        const rowsDrawn = [...surface.querySelectorAll('[data-testid=tile-rows] li')]
        expect(rowsDrawn.map((row) => drawnRuns(row)[0]), told).toEqual(rows?.rows ?? [])
        const rest = surface.querySelector('[data-testid=tile-rows] > button')
        expect(rest?.textContent?.trim() ?? '', told).toBe(rows?.rest ?? '')
        const asks = rowsDrawn.flatMap((row) => [...row.querySelectorAll('button')])
        expect(asks.length, told).toBe(rowsDrawn.filter((row) => (row as HTMLElement).dataset.state === 'asked').length)
        expect(controls, told).toEqual([title, ...asks, ...(rest ? [rest] : [])])
      }
      for (const lead of rows || (isOpened && (isCounted || isTallied || isEmpty)) ? [] : leading(given, glance)) expect(words.toLowerCase(), told).toContain(lead.toLowerCase())
      if (leads.by === 'picture' && !rows) expect(surface.querySelector('img')?.getAttribute('src'), told).toMatch(/^\/api\/outputs\/x/)
      const isLost = given.at === null && leads.kind === 'status' && leads.note === short
      expect(words.split(short || '\0').length - 1, told).toBe(short && (isOpened ? why === short : isEmpty || isLost) ? 1 : 0)
      if (why && why !== short) expect(words.split(why).length - 1, told).toBe(isOpened || cause(given) ? 1 : 0)
      const labels = [...surface.querySelectorAll('[aria-label]')].map((element) => element.getAttribute('aria-label')!)
      const hidden = [...surface.querySelectorAll('[data-testid^=block-] .sr-only, [data-testid=tile-rows] .sr-only')].map((element) => element.textContent!)
      expect(strangeWords(given, [words, ...labels, ...hidden].join('\n').replaceAll(why || '\0', ' ').replaceAll(short || '\0', ' '), isOpened ? OPENED_ITS_OWN : TILES_ITS_OWN), told).toEqual([])
    }
  }
}]
