<script setup lang="ts">
// The tile of a panel of the dashboard, a part of the App's own, in each
// kind of thing that leads one and each size, then as it is read, as it
// could not be, and with nothing to say, each in an element named
// kit-tile-<state>. The grid is a stand-in for the board's. Its panels are
// made up, in kit/panels.ts. e2e/kit/panel-tile.mjs drives it.
import { reactive } from 'vue'
import PanelTile from '@/components/PanelTile.vue'
import type { HeldPanel } from '@/lib/dashboard'
import { KINDS, LONGS, NOW, STATES, shareAlone, unread } from '../panels'

type Size = 'small' | 'wide' | 'tall'
const SPANS: Record<Size, string> = { small: '', wide: 'col-span-2', tall: 'row-span-2' }
const shown = (name: string, panel: HeldPanel, size: Size = 'small') => ({ name, panel, size })
const kebab = (name: string) => name.replace(/[A-Z]/g, (letter) => `-${letter.toLowerCase()}`)

const kinds = (['small', 'wide', 'tall'] as const).map((size) => Object.entries(KINDS).map(([kind, panel]) => shown(`${kind}-${size}`, panel, size)))
const states = [...Object.entries(STATES).map(([state, panel]) => shown(kebab(state), panel, state === 'kept' || state === 'again' ? 'wide' : 'small')), shown('loading-tall', STATES.loading, 'tall'), shown('kept-small', STATES.kept), shown('lost-wide', STATES.lost, 'wide')]
const longs = [...Object.entries(LONGS).map(([state, panel]) => shown(kebab(state), panel, state === 'many' ? 'tall' : state === 'longPicture' ? 'wide' : 'small')), shown('long-wide', LONGS.long, 'wide'), shown('long-who-wide', LONGS.longWho, 'wide')]
const GROUPS = [...kinds, states, longs]

// Six panels as a board would set them.
const BOARD = [shown('time', KINDS.time, 'tall'), shown('picture', KINDS.picture), shown('status', KINDS.status), shown('who', KINDS.who, 'wide'), shown('share-alone', shareAlone), shown('share', KINDS.share)]

// Two whose control to try again is answered when the drive says so, by an
// event on what holds each: kit-answer, whose detail is the kind of the
// failure it is answered with, or null for one that is read. One shows what
// it held before, and one was never read.
const answered = reactive({ ...STATES.kept })
const filled = reactive({ ...unread })
const ask = (panel: HeldPanel) => (panel.refreshing = true)
function answer(panel: HeldPanel, { detail: failure }: CustomEvent<string | null>, read: HeldPanel) {
  Object.assign(panel, failure === null ? read : { failure, refreshing: false })
}
const pressed = reactive({ count: 0 })
</script>

<template>
  <div class="mx-auto flex max-w-column flex-col gap-3 px-3 py-8">
    <h2 class="text-xl font-semibold">panel, tile</h2>
    <div v-for="(group, index) in GROUPS" :key="index" class="grid grid-flow-dense grid-cols-2 gap-3 md:grid-cols-4">
      <div v-for="{ name, panel, size } in group" :key="name" :data-testid="`kit-tile-${name}`" :class="['grid min-w-0', SPANS[size]]"><PanelTile :panel="panel" :now="NOW" :size="size" /></div>
    </div>
    <div data-testid="kit-tile-answered" class="grid" :data-pressed="pressed.count" @kit-answer="answer(answered, $event, KINDS.who)"><PanelTile :panel="answered" :now="NOW" size="wide" @press="pressed.count += 1" @retry="ask(answered)" /></div>
    <div data-testid="kit-tile-filled" class="grid grid-cols-2 gap-3" @kit-answer="answer(filled, $event, KINDS.share)"><PanelTile :panel="filled" :now="NOW" @retry="ask(filled)" /></div>
    <div data-testid="kit-tile-board" class="grid grid-flow-dense grid-cols-2 gap-3">
      <PanelTile v-for="{ name, panel, size } in BOARD" :key="name" :panel="panel" :now="NOW" :size="size" :class="SPANS[size]" />
    </div>
  </div>
</template>
