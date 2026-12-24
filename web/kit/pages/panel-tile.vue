<script setup lang="ts">
// The tile of a panel of the dashboard, a part of the App's own, in each
// kind of thing that leads one and each size, then with its rows, as it is
// read, as it could not be, and with nothing to say, each in an element
// named kit-tile-<state>. The grid is a stand-in for the board's. Its panels
// are made up, in kit/panels.ts. e2e/kit/panel-tile.mjs drives it.
import { reactive } from 'vue'
import PanelTile from '@/components/PanelTile.vue'
import type { HeldPanel, PanelSize } from '@/lib/dashboard'
import { AGENT, KINDS, LONGS, NOW, ROWS, STATES, TOOLS, shareAlone, tenAsked, threeAsked } from '../panels'

const SPANS: Record<PanelSize, string> = { small: '', wide: 'col-span-2', tall: 'row-span-2' }
const shown = (name: string, panel: HeldPanel, size: PanelSize = 'small', more: { takesReplies?: boolean; quoted?: number[]; told?: boolean } = {}) => ({ name, panel: { ...panel, size }, more })
const kebab = (name: string) => name.replace(/[A-Z]/g, (letter) => `-${letter.toLowerCase()}`)

const kinds = (['small', 'wide', 'tall'] as const).map((size) => Object.entries(KINDS).map(([kind, panel]) => shown(`${kind}-${size}`, panel, size)))
// Those whose rows take a reply, and one of them in a view that takes none.
const rows = [
  ...Object.entries(ROWS).map(([state, panel]) => shown(kebab(state), panel, 'wide', { takesReplies: true, quoted: state === 'standing' ? [4] : [] })),
  shown('asked-to-read', threeAsked, 'wide'),
]
const states = [
  ...Object.entries(STATES).map(([state, panel]) => shown(kebab(state), panel, state === 'kept' || state === 'again' ? 'wide' : 'small')),
  shown('kept-small', STATES.kept), shown('kept-told', STATES.kept, 'small', { told: true }), shown('lost-wide', STATES.lost, 'wide'), shown('working-tall', STATES.working, 'tall'),
  shown('connected-wide', STATES.connected, 'wide'), shown('empty-wide', STATES.empty, 'wide'), shown('connected-tall', STATES.connected, 'tall'),
  ...Object.entries(TOOLS).map(([kind, panel]) => shown(`tool-${kind}`, panel)),
]
const longs = [...Object.entries(LONGS).map(([state, panel]) => shown(kebab(state), panel, state === 'many' ? 'tall' : state === 'longPicture' || state === 'longAsked' ? 'wide' : 'small', { takesReplies: true })), shown('long-wide', LONGS.long, 'wide'), shown('long-who-wide', LONGS.longWho, 'wide')]
const GROUPS = [...kinds, rows, states, longs]

// Tiles as a board would set them.
const BOARD = [shown('questions', threeAsked, 'wide', { takesReplies: true }), shown('time', KINDS.time, 'tall'), shown('aged', STATES.aged), shown('status', KINDS.status), shown('who', KINDS.who, 'wide'), shown('share-alone', shareAlone), shown('working', STATES.working), shown('picture', KINDS.picture, 'wide'), shown('wanting', STATES.wanting), shown('connected', TOOLS.account)]

// One that says on what holds it what was pressed, in order; and one whose
// drive says, by an event on what holds it, that a panel of another state is
// what was read.
const pressed = reactive<string[]>([])
const READ: Record<string, HeldPanel> = Object.fromEntries(Object.entries({ kept: STATES.kept, again: STATES.again, filled: KINDS.who }).map(([which, panel]) => [which, { ...panel, size: 'wide' }]))
const read = reactive({ panel: READ.kept })
</script>

<template>
  <div class="mx-auto flex max-w-column flex-col gap-3 px-3 py-8 max-[22rem]:px-2.5">
    <h2 class="text-xl font-semibold">panel, tile</h2>
    <div v-for="(group, index) in GROUPS" :key="index" class="grid grid-flow-dense grid-cols-2 gap-panel md:grid-cols-4">
      <div v-for="{ name, panel, more } in group" :key="name" :data-testid="`kit-tile-${name}`" :class="['grid min-w-0', SPANS[panel.size]]"><PanelTile :panel="panel" :now="NOW" :agent="AGENT" v-bind="more" /></div>
    </div>
    <div data-testid="kit-tile-pressed" class="grid" :data-pressed="pressed.join(' ')"><PanelTile :panel="tenAsked" :now="NOW" :agent="AGENT" takes-replies @press="pressed.push('press')" @reply="(number) => pressed.push(`reply-${number}`)" /></div>
    <div data-testid="kit-tile-read" class="grid" @kit-read="read.panel = READ[($event as CustomEvent<string>).detail]"><PanelTile :panel="read.panel" :now="NOW" :agent="AGENT" /></div>
    <div data-testid="kit-tile-board" class="grid grid-flow-dense grid-cols-2 gap-3">
      <PanelTile v-for="{ name, panel, more } in BOARD" :key="name" :panel="panel" :now="NOW" :agent="AGENT" v-bind="more" :class="SPANS[panel.size]" />
    </div>
  </div>
</template>
