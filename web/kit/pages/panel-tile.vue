<script setup lang="ts">
// The tile of a panel of the dashboard, a part of the App's own, in each
// kind of thing that leads one and each size, then with its rows, as it is
// read, as it could not be, and with nothing to say, and a day of a service at
// each size, each in an element
// named kit-tile-<state>, side by side; kit/pages/dashboard-page.vue stands
// tiles as the dashboard does. Its panels are made up, in kit/panels.ts.
// e2e/kit/panel-tile.mjs drives it.
import { reactive, ref } from 'vue'
import PanelTile from '@/components/PanelTile.vue'
import type { HeldPanel, PanelSize } from '@/lib/dashboard'
import { acrossOf, heightOf } from '@/lib/panel-glance'
import { AGENT, CAUSES, DAYS, KINDS, LINES, LONGS, NOW, ROWS, STATES, TOOLS, UNANSWERED, UNDER, longDay, noneAsked, quoting, tenAsked, threeAsked } from '../panels'

const shown = (name: string, panel: HeldPanel, size: PanelSize = 'small', more: { takesReplies?: boolean; quoted?: number[]; told?: boolean } = {}) => ({ name, panel: { ...panel, size }, more })
// Where a tile stands, of a grid as a wall's is: as many rows and columns as
// its panel's definition says.
const placeOf = (panel: HeldPanel) => ({ gridArea: `span ${heightOf(panel.size, panel.rows)} / span ${acrossOf(panel.size)}` })
const kebab = (name: string) => name.replace(/[A-Z]/g, (letter) => `-${letter.toLowerCase()}`)

const kinds = (['small', 'wide', 'tall'] as const).map((size) => Object.entries(KINDS).map(([kind, panel]) => shown(`${kind}-${size}`, panel, size)))
// One that asks for rows and has none; and those whose rows take a reply, and
// one of them in a view that takes none.
const rows = [
  shown('none-asked', noneAsked, 'wide'),
  ...Object.entries(ROWS).map(([state, panel]) => shown(kebab(state), panel, 'wide', { takesReplies: true, quoted: state === 'standing' ? [4] : [] })),
  shown('asked-to-read', threeAsked, 'wide'),
]
const states = [
  ...Object.entries(STATES).map(([state, panel]) => shown(kebab(state), panel, state === 'kept' || state === 'again' ? 'wide' : 'small')),
  shown('kept-small', STATES.kept), shown('kept-told', STATES.kept, 'small', { told: true }), shown('lost-wide', STATES.lost, 'wide'), shown('working-tall', STATES.working, 'tall'),
  shown('connected-wide', STATES.connected, 'wide'), shown('empty-wide', STATES.empty, 'wide'), shown('connected-tall', STATES.connected, 'tall'),
  ...Object.entries(LINES).map(([state, panel]) => shown(kebab(state), panel)), shown('empty-kept-wide', LINES.emptyKept, 'wide'), shown('connected-kept-wide', STATES.connectedKept, 'wide'),
  ...Object.entries(TOOLS).map(([kind, panel]) => shown(`tool-${kind}`, panel)),
]
const longs = [...Object.entries(LONGS).map(([state, panel]) => shown(kebab(state), panel, state === 'many' ? 'tall' : ['longPicture', 'longAsked', 'longOne', 'longOneKept', 'longRows', 'longOneItem'].includes(state) ? 'wide' : 'small', { takesReplies: true })), shown('long-wide', LONGS.long, 'wide'), shown('long-who-wide', LONGS.longWho, 'wide')]
const causes = [shown('cause-longer', CAUSES.longer), shown('cause-longest', CAUSES.longest), shown('cause-longest-tall', CAUSES.longest, 'tall'), shown('cause-state', CAUSES.state), shown('cause-empty', CAUSES.empty), shown('cause-told', CAUSES.state, 'small', { told: true })]
const under = Object.entries(UNDER).map(([kind, panel]) => shown(`under-${kind}`, panel))
// A day of a service in each of its states, and why it could not be read, at
// each size; and one on a wall of one column.
const days = (['small', 'wide', 'tall'] as const).map((size) => [
  ...Object.entries({ ...DAYS, long: longDay }).map(([state, panel]) => shown(`day-${state}-${size}`, panel, size)),
  ...Object.entries(UNANSWERED).map(([reason, panel]) => shown(`day-${reason.replaceAll('_', '-')}-${size}`, panel, size)),
])
const GROUPS = [...kinds, rows, states, longs, causes, under, ...days]

// One that says on what holds it what was pressed, in order; one whose
// question is quoted by a press on it, and no more by another; and one whose
// drive says, by an event on what holds it, that a panel of another state is
// what was read.
const pressed = reactive<string[]>([])
const quoted = ref<number[]>([])
const READ: Record<string, HeldPanel> = Object.fromEntries(Object.entries({ kept: STATES.kept, again: STATES.again, filled: KINDS.who }).map(([which, panel]) => [which, { ...panel, size: 'wide' }]))
const read = reactive({ panel: READ.kept })
</script>

<template>
  <div class="mx-auto flex max-w-column flex-col gap-3 px-3 py-8 max-[22rem]:px-2.5">
    <h2 class="text-xl font-semibold">panel, tile</h2>
    <div v-for="(group, index) in GROUPS" :key="index" class="grid grid-flow-dense auto-rows-[var(--min-height-panel-row)] grid-cols-2 gap-panel md:grid-cols-4">
      <div v-for="{ name, panel, more } in group" :key="name" :data-testid="`kit-tile-${name}`" class="grid min-w-0" :style="placeOf(panel)"><PanelTile :panel="panel" :now="NOW" :agent="AGENT" v-bind="more" /></div>
    </div>
    <div data-testid="kit-tile-day-narrow" class="grid w-60"><PanelTile :panel="{ ...DAYS.twelve, size: 'wide' }" :now="NOW" :agent="AGENT" :across="1" /></div>
    <div data-testid="kit-tile-pressed" class="grid" :data-pressed="pressed.join(' ')"><PanelTile :panel="tenAsked" :now="NOW" :agent="AGENT" takes-replies @press="pressed.push('press')" @reply="(number) => pressed.push(`reply-${number}`)" /></div>
    <div data-testid="kit-tile-quoting" class="grid"><PanelTile :panel="quoting" :now="NOW" :agent="AGENT" takes-replies :quoted="quoted" @reply="(number) => (quoted = quoted.includes(number) ? [] : [number])" /></div>
    <div data-testid="kit-tile-read" class="grid" @kit-read="read.panel = READ[($event as CustomEvent<string>).detail]"><PanelTile :panel="read.panel" :now="NOW" :agent="AGENT" /></div>
  </div>
</template>
