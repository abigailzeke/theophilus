<script setup lang="ts">
// A panel of the dashboard opened, a part of the App's own: a control for
// each, in an element named kit-panel-dialog-<state>, and the one dialog that
// they open, which is on the page only while it is open. Each kind of block,
// and each at its longest; ten questions, where a reply is taken and where
// none is; files that open and files that do not; a panel read for the first
// time, in each of its shapes, one that could not be loaded, and one that could
// not be read again; a tool in each of its states; one that has gone, as its
// view gives it then; one that holds nothing; and a day of a service, with
// nothing in it, whole, at its longest, and as it could not be read. Its panels are made up, in
// kit/panels.ts, but for those that a tile has no use for, which are here.
//
// The page says on what holds it what the dialog said, in order. The control
// that asks for a panel again has it asked for, as the dashboard would, and
// e2e/kit/panel-dialog.mjs, which drives the page, says by an event there
// how that was answered: `failed`, or `filled`.
import { computed, reactive, ref } from 'vue'
import PanelDialog from '@/components/PanelDialog.vue'
import { Button } from '@/components/ui/button'
import { goneFrom, type HeldPanel } from '@/lib/dashboard'
import { AGENT, CAUSES, DAYS, KINDS, LONGS, NOW, STATES, TOOLS, UNANSWERED, files, held, longDay, tenAsked } from '../panels'

interface Opened {
  panel: HeldPanel
  takesReplies?: boolean
  quoted?: number[]
  retries?: boolean
}
const kebab = (name: string) => name.replace(/[A-Z]/g, (letter) => `-${letter.toLowerCase()}`)
const each = (panels: Record<string, HeldPanel>, more: Omit<Opened, 'panel'> = {}, of = '') => Object.fromEntries(Object.entries(panels).map(([name, panel]) => [`${of}${kebab(name)}`, { panel, ...more }]))

const earlier = { at: new Date(2027, 3, 15, 7, 56) }
// The same panel before any of it was read; and once it was read, and could
// not be read again, for the longest cause there is.
const unread = (panel: HeldPanel): HeldPanel => ({ ...panel, blocks: [], count: null, at: null })
const { failure, reason } = CAUSES.longest
const kept = (panel: HeldPanel): HeldPanel => ({ ...panel, ...earlier, failure, reason })

const { time, who, picture, title, share, status, pair, line } = KINDS
const { never, neverConnected, neverSeen, neverPending, keptWell, aged, empty, nothing, connected, wanting, wrong, wantingSilent, off, working } = STATES
const trains = { title: 'Trains', mark: 'tool', tool: 'connection:trains', kind: 'connection' }
const WELL = { kind: 'status', tone: 'good', text: 'On time', note: 'Checked', time: new Date(2027, 3, 15, 7, 50).toISOString() }
const FARES = { kind: 'pairs', pairs: [{ name: 'To Siena', value: '£9' }, { name: 'To Pisa', value: '£12' }] }

const PANELS: Record<string, Opened> = {
  ...each({ time, who, picture, title, share, status, pair, line, aged, working }),
  'asked': { panel: tenAsked, takesReplies: true, quoted: [4] },
  'asked-to-read': { panel: tenAsked },
  'kept-asked': { panel: kept(tenAsked), takesReplies: true },
  ...each({ files }),
  ...each({ rows: unread(time), pictures: unread(picture), reading: unread(share) }, {}, 'first-'),
  ...each({ never, neverConnected, neverLongest: CAUSES.longest, neverAgain: { ...never, refreshing: true } }),
  ...each({ long: kept(LONGS.many), again: { ...kept(time), refreshing: true }, well: keptWell }, {}, 'kept-'),
  ...each({ connected: { ...connected, kind: 'account' }, wanting: { ...wanting, kind: 'connection' }, wrong, pending: neverPending, off, notSeen: neverSeen, silent: wantingSilent, ofNoKind: TOOLS.new }, {}, 'tool-'),
  // A state of now over blocks that are not, and a connected tool that says
  // how it stands itself.
  'tool-over-blocks': { panel: held({ ...trains, state: 'needs sign-in', failure: 'failed', blocks: [WELL, FARES] }, earlier) },
  'tool-with-status': { panel: held({ ...trains, state: 'connected', blocks: [WELL, FARES] }) },
  ...each({ tool: goneFrom({ ...connected, kind: 'account' }), agenda: goneFrom({ ...time, ...earlier }), long: goneFrom({ ...LONGS.longLine, ...earlier }) }, { retries: false }, 'gone-'),
  ...each({ empty, nothing }),
  ...each({ none: DAYS.none, twelve: DAYS.twelve, kept: DAYS.kept, past: DAYS.past, unread: UNANSWERED.store_unavailable!, long: longDay }, {}, 'day-'),
  // Those whose tile has one row alone are others of these, once opened.
  ...each(Object.fromEntries(Object.entries(LONGS).filter(([, { rows }]) => rows !== 1)), { takesReplies: true }),
  // The longest title and the longest cause over blocks that each have room
  // enough by themselves.
  'long-head': { panel: kept({ ...share, title: LONGS.longLine.title, blocks: [...share.blocks, ...pair.blocks, ...status.blocks, ...line.blocks] }) },
}

const opened = ref<string | null>(null)
const said = reactive<string[]>([])
// How the panel now open stands, where that is not as it was opened.
const read = ref<Partial<HeldPanel>>({})
const shown = computed(() => (opened.value === null ? null : { ...PANELS[opened.value], panel: { ...PANELS[opened.value].panel, ...read.value } }))

function open(name: string) {
  read.value = {}
  opened.value = name
}
function closed() {
  said.push('close')
  opened.value = null
}
function retried() {
  said.push('retry')
  read.value = { ...read.value, refreshing: true }
}
// What fills a panel that was read for the first time, or that could not be.
const FILLED: Record<string, HeldPanel> = { 'first-rows': time, 'first-pictures': picture, 'first-reading': share, 'never-again': status, 'long-rows': { ...LONGS.longRows, failure: null } }
function answered({ detail }: CustomEvent<'failed' | 'filled'>) {
  const { failure } = PANELS[opened.value!].panel
  read.value = detail === 'failed' ? { ...read.value, failure: failure ?? 'unreachable', refreshing: false } : { ...FILLED[opened.value!], refreshing: false }
}
</script>

<template>
  <div data-testid="panel-dialogs" class="mx-auto flex max-w-column flex-col gap-3 px-4 py-8" :data-said="said.join(' ')" @kit-read="answered($event as CustomEvent)">
    <h2 class="text-xl font-semibold">panel, opened</h2>
    <div class="flex flex-wrap items-start gap-2">
      <div v-for="(_, name) in PANELS" :key="name" :data-testid="`kit-panel-dialog-${name}`"><Button variant="outline" aria-haspopup="dialog" @click="open(name)">{{ name.replaceAll('-', ' ') }}</Button></div>
    </div>
    <PanelDialog v-if="shown" :panel="shown.panel" :now="NOW" :agent="AGENT" :takes-replies="shown.takesReplies" :quoted="shown.quoted" :retries="shown.retries" @close="closed" @retry="retried" @reply="(number) => said.push(`reply-${number}`)" @view="({ name }) => said.push(`view-${name}`)" @read="({ name }) => said.push(`read-${name}`)" />
  </div>
</template>
