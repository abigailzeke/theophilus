<script setup lang="ts">
// Tiles of the dashboard on the kit's wall, as a board stands them: three,
// twelve and forty, each wall in an element named kit-tiles-<how many>, which
// says what was pressed on it, in order, by the tile's number. How large each
// tile is, the wall is told by what the panel and its glance say, and nothing
// here knows one panel from another; how many rows it was told of a tile
// stands on the tile. One can be lifted and carried, and what it holds then
// answers nothing. Its panels are made up, in kit/panels.ts.
// e2e/kit/panel-wall.mjs drives it.
import { reactive } from 'vue'
import PanelTile from '@/components/PanelTile.vue'
import { Wall, type Thing } from '@/components/ui/wall'
import type { HeldPanel, PanelSize } from '@/lib/dashboard'
import { glanceOf } from '@/lib/glance'
import { heightOf } from '@/lib/panel-glance'
import { AGENT, KINDS, NOW, ROWS, STATES, TOOLS, shareAlone } from '../panels'

const ACROSS: Record<PanelSize, number> = { small: 1, wide: 2, tall: 1 }
const sized = (size: PanelSize, panel: HeldPanel): HeldPanel => ({ ...panel, size })

// A dozen of every size, and then one in each state there is.
const BOARD = [
  sized('wide', ROWS.threeAsked), sized('tall', KINDS.time), sized('small', STATES.aged),
  sized('small', KINDS.status), sized('wide', KINDS.who), sized('small', shareAlone), sized('tall', STATES.working), sized('wide', KINDS.picture),
  sized('small', STATES.wanting), sized('small', TOOLS.account), sized('small', STATES.off), sized('wide', ROWS.agenda),
]
const PANELS = new Map([...BOARD, ...Object.values(STATES)].map((panel, at) => [String(at + 1), panel]))
const THINGS = new Map([...PANELS].map(([id, panel]): [string, Thing] => [id, { id, across: ACROSS[panel.size], down: heightOf(glanceOf(panel, NOW), panel.size) }]))
const walls = reactive([3, 12, 40].map((count) => ({ count, things: [...THINGS.values()].slice(0, count), pressed: [] as string[] })))

function take(wall: (typeof walls)[number], order: readonly string[]) {
  wall.things = order.map((id) => THINGS.get(id)!)
}
</script>

<template>
  <div class="mx-auto flex max-w-[77rem] flex-col gap-10 px-4 py-8 max-[22rem]:px-2.5">
    <h2 class="text-xl font-semibold">panel, tiles on the wall</h2>
    <div v-for="wall in walls" :key="wall.count" :data-testid="`kit-tiles-${wall.count}`" :data-pressed="wall.pressed.join(' ')">
      <Wall v-slot="{ id, held }" :things="wall.things" :rest="250" by-mouse @drop="(order) => take(wall, order)">
        <PanelTile :data-panel="id" :data-rows="THINGS.get(id)!.down" :panel="PANELS.get(id)!" :now="NOW" :agent="AGENT" takes-replies :inert="held" @press="wall.pressed.push(id)" @reply="(number) => wall.pressed.push(`${id}-reply-${number}`)" />
      </Wall>
    </div>
  </div>
</template>
