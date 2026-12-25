<script setup lang="ts">
// The kit's wall: three, twelve and forty numbered boxes of different sizes,
// one of them with some lines and a link in it, each wall in an element named
// kit-wall-<how many>, in a view of its own that scrolls beneath a top, as
// the App's views do, with something under the wall in it. A press on a box
// picks it, and one that is held answers nothing. Under each view: what
// arranging asks of a wall, a shorter rest and a mouse that lifts; the box
// picked taken earlier, later or first; and what the wall said last. Its
// words are placeholders.
// e2e/kit/wall.mjs drives it.
import { reactive, useTemplateRef } from 'vue'
import { Button } from '@/components/ui/button'
import { Wall, type Thing } from '@/components/ui/wall'

// How long a finger rests while the wall is read, and while it is arranged.
const LONG = 500
const SHORT = 250

// How many columns and rows each box is, by its number: the first twelve; the
// next, one of each; and the last four of forty. Among twelve, the tenth has
// to grow at most widths, or a hole would be left before the wide ones that
// follow it. And as one of forty is carried among the last of them, the wall
// has a row fewer, and what stands under it goes up.
type Size = [across: number, down: number]
const FIRST: Size[] = [[2, 4], [1, 4], [1, 2], [1, 2], [2, 2], [1, 2], [2, 2], [2, 2], [1, 2], [1, 1], [2, 2], [2, 2]]
const LAST: Size[] = [[1, 2], [2, 1], [1, 2], [1, 1]]
const SIZES = [...FIRST, ...Array.from({ length: 40 - FIRST.length - LAST.length }, (): Size => [1, 1]), ...LAST]
const boxes = (count: number): Thing[] => SIZES.slice(0, count).map(([across, down], at) => ({ id: String(at + 1), across, down }))
const walls = reactive([3, 12, 40].map((count) => ({ count, things: boxes(count), arranging: false, picked: '', said: '' })))
type Shown = (typeof walls)[number]
const parts = useTemplateRef<InstanceType<typeof Wall>[]>('parts')

function put(wall: Shown, order: readonly string[]) {
  wall.things = order.map((id) => wall.things.find((thing) => thing.id === id)!)
}
// A single press, for the box picked, which does nothing where none is or no
// order takes it there.
function step(at: number, asked: (part: InstanceType<typeof Wall>, id: string) => readonly string[] | null) {
  const order = asked(parts.value![at], walls[at].picked)
  if (order) put(walls[at], order)
}
function drop(wall: Shown, order: readonly string[]) {
  put(wall, order)
  wall.said = `dropped ${order.join()}`
}
</script>

<template>
  <div class="mx-auto flex max-w-[77rem] flex-col gap-10 py-8 md:px-4">
    <h2 class="px-4 text-xl font-semibold">wall</h2>
    <section v-for="(wall, at) in walls" :key="wall.count" :data-testid="`kit-wall-${wall.count}`" class="flex flex-col gap-3">
      <div class="relative h-160 overflow-hidden bg-background">
        <div data-testid="view" class="absolute inset-0 overflow-x-hidden overflow-y-auto overscroll-contain scroll-pt-15 px-4 pt-17 pb-8 max-[22rem]:px-2.5">
          <Wall ref="parts" v-slot="{ id, held }" :things="wall.things" :rest="wall.arranging ? SHORT : LONG" :by-mouse="wall.arranging" @lift="(id) => (wall.said = `lifted ${id}`)" @carry="(order) => (wall.said = `carried ${order.join()}`)" @drop="(order) => drop(wall, order)" @put-back="wall.said = 'put back'">
            <div class="relative flex min-w-0 flex-col items-start rounded-panel bg-agent-tile px-4 py-2 text-agent-tile-foreground" :inert="held">
              <button type="button" class="min-h-target min-w-target text-left text-lg font-semibold after:absolute after:inset-0 after:rounded-panel focus-visible:outline-none focus-visible:after:outline-3 focus-visible:after:outline-ring aria-pressed:after:outline-3 aria-pressed:after:-outline-offset-3 aria-pressed:after:outline-primary-text" :aria-label="`Box ${id}`" :aria-pressed="wall.picked === id" @click="wall.picked = wall.picked === id ? '' : id">{{ id }}</button>
              <template v-if="id === '1'">
                <p v-for="line in 3" :key="line" class="py-2.5">Line {{ line }} of what it holds.</p>
                <a href="#kit" class="relative z-1 inline-flex min-h-target items-center underline">A link in it</a>
              </template>
            </div>
          </Wall>
          <p data-testid="under" class="min-h-60 py-6 text-sm text-muted-foreground">What stands under the wall.</p>
        </div>
        <p data-testid="top" class="absolute inset-x-0 top-0 flex h-15 items-center bg-background px-5 font-semibold">{{ wall.count }} boxes</p>
      </div>
      <div class="flex flex-wrap gap-2 px-4">
        <Button data-testid="arrange" variant="outline" :aria-pressed="wall.arranging" @click="wall.arranging = !wall.arranging">Arrange</Button>
        <Button data-testid="earlier" variant="outline" @click="step(at, (part, id) => part.stepped(id, -1))">Earlier</Button>
        <Button data-testid="later" variant="outline" @click="step(at, (part, id) => part.stepped(id, 1))">Later</Button>
        <Button data-testid="first" variant="outline" @click="step(at, (part, id) => part.first(id))">First</Button>
      </div>
      <p class="px-4 text-xs wrap-anywhere text-muted-foreground">In the hand: <span data-testid="held">{{ parts?.[at]?.held ?? 'none' }}</span>. Last said: <span data-testid="said">{{ wall.said || 'nothing' }}</span>. Drawn: <span data-testid="drawn">{{ parts?.[at]?.drawn.join() }}</span>.</p>
    </section>
  </div>
</template>
