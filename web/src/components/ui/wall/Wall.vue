<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import type { Thing } from '@/lib/wall'
import { nextTick, onBeforeUpdate, onUpdated, useTemplateRef, watch } from 'vue'
import { useDrag } from '@/lib/drag'
import { glideAll } from '@/lib/motion'
import { cn } from '@/lib/utils'
import { useWall } from '@/lib/wall'

// Things of different sizes on a grid with no hole between them, written in
// the order they are read in, each drawn by the caller's slot, which is given
// its ID, whether it is in the user's hand, and how many columns it stands
// across, which is fewer than it asks for where the wall has no more. Each has
// as many rows as it asks for, or more where that closes a hole, and a row is
// as high as any other whatever stands in it, and higher in larger text. So
// what a thing holds has to keep to its rows: it would lie over the thing
// below it, and never move that.
//
// One can be lifted and carried to another place (lib/drag.ts): by a finger
// that rests on it for `rest` milliseconds, or by none where that is null;
// and, with `by-mouse`, by a mouse without a rest. While it is in the hand it
// stands over the others, the place it would take is marked, and those that
// make way for it glide there, unless less motion is asked for.
//
// What the finger came down on has to stay in the page until it lets go,
// since a touch is heard no more once its element has left, and the thing is
// then put back. So a caller that wants nothing in a held thing to answer
// makes what it draws there `inert`, by the slot's `held`, and never takes a
// control of it away, or draws it as something else, while a finger is down.
//
// It says that a thing was lifted; each order it would make as it goes; the
// order it was dropped in, which may be the one it came from; and that it was
// put back, as it is at once when it goes from `things`. The order is the
// caller's: each one said is the one it gave with that one thing moved, and
// it is drawn as `things` has it once a thing is let go, so one that is not
// taken goes back.
//
// For a page's own controls it gives which one is in the hand, and what puts
// that back; the order the things are drawn in, which is of this width alone
// and not one to keep; and the orders that single presses make: `stepped`, one
// step earlier or later, and `first`. Both give null for an ID that is not on
// the wall. `stepped` gives null too where no order takes the thing that way:
// the first has no earlier, and later may have none for one that is not the
// last, where the grid closes the hole with it. A control for it is then shown
// as off.
const props = withDefaults(defineProps<{
  things: readonly Thing[]
  rest?: number | null
  byMouse?: boolean
  class?: HTMLAttributes['class']
}>(), { rest: null })
const emit = defineEmits<{
  lift: [id: string]
  carry: [order: readonly string[]]
  drop: [order: readonly string[]]
  'put-back': []
}>()
defineSlots<{ default: (props: { id: string, held: boolean, across: number }) => unknown }>()

const list = useTemplateRef<HTMLElement>('list')
const items = new Map<string, HTMLElement>()
function keep(id: string, item: HTMLElement | null) {
  if (item) items.set(id, item)
  else items.delete(id)
}

const { columns, placed, held, order, ownHeight, lift, carry, letGo, drawn, first, stepped } = useWall(() => props.things, list)

function thingAt(target: Node) {
  for (const [id, place] of items) if (place.contains(target)) return { id, place, part: place.querySelector<HTMLElement>(':scope > [data-slot=wall-part]')! }
  return null
}
const { putBack } = useDrag({
  wall: list,
  thingAt,
  rest: () => props.rest,
  byMouse: () => props.byMouse,
  ownHeight,
  lift(id) {
    lift(id)
    emit('lift', id)
  },
  carry(by) {
    const order = carry(by)
    if (order) emit('carry', order)
  },
  drop: () => emit('drop', letGo()),
  putBack() {
    letGo()
    emit('put-back')
  },
})
defineExpose({ held, putBack, drawn, first, stepped })
// One that goes from the wall while it is in the hand leaves nothing to
// carry.
watch(held, (id) => {
  if (id === null) putBack()
})

// What changes its place glides there, but for the one in the hand, or just
// let go of, which is drawn from the hand.
watch([order, held], ([, now], [, was]) => {
  const others = [...items].filter(([id]) => id !== now && id !== was)
  void glideAll(others.map(([, item]) => item), nextTick)
})

// What has the focus loses it as its thing is written elsewhere in the page,
// and is given it back once the wall is drawn, which may be more than once
// for one change; or as its thing is made inert in the hand, and is given it
// back once that is let go. It is never taken from what the user has moved it
// to meanwhile.
let focused: HTMLElement | null = null
onBeforeUpdate(() => {
  const { activeElement } = document
  if (activeElement instanceof HTMLElement && list.value!.contains(activeElement)) focused = activeElement
})
onUpdated(() => {
  if (document.activeElement === document.body) focused?.focus({ preventScroll: true })
  if (held.value === null) focused = null
})
</script>

<template>
  <!-- A browser that scrolls to hold still what it shows would follow the
       things as they change places, by a single press too, and move the page.
       While one is held it does not for what is under the wall either
       (lib/drag.ts). -->
  <ul
    ref="list"
    data-slot="wall"
    role="list"
    :class="cn('grid min-w-0 auto-rows-[var(--min-height-panel-row)] gap-panel [overflow-anchor:none]', props.class)"
    :style="{ gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))` }"
  >
    <!-- Its duration and its curve are its glide's: no change of a style of
         its own takes them. -->
    <li
      v-for="{ id, row, column, across, down } in placed"
      :key="id"
      :ref="(item) => keep(id, item as HTMLElement | null)"
      data-slot="wall-item"
      :class="['relative grid min-w-0 transition-none duration-base ease-standard', id === held && 'z-3']"
      :style="{ gridArea: `${row + 1} / ${column + 1} / span ${down} / span ${across}` }"
    >
      <div v-if="id === held" data-slot="wall-place" aria-hidden="true" class="absolute inset-0 rounded-panel border-2 border-dashed border-primary-text/60 bg-primary-subtle/70" />
      <div
        data-slot="wall-part"
        :class="[
          'relative grid min-w-0 transition-[scale,box-shadow] duration-base ease-standard motion-reduce:transition-none',
          (rest !== null || byMouse) && 'select-none [-webkit-touch-callout:none]',
          id === held && 'rounded-panel shadow-xl',
        ]"
      >
        <slot :id="id" :held="id === held" :across="across" />
      </div>
    </li>
  </ul>
</template>
