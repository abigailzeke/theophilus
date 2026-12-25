<script setup lang="ts" generic="T">
import type { HTMLAttributes } from 'vue'
import { ChevronRightIcon } from '@lucide/vue'
import { computed } from 'vue'
import { ItemGroup } from '@/components/ui/item'
import { cn } from '@/lib/utils'

// The rows of a block that has several, split by hairlines from the start
// of their words to their end: all of them, or, with `most`, the first of
// them, and then one row more, a control, which says what is left out, by
// `rest`, and says by `more` that it was pressed. Each row is its caller's,
// in the slot, and known by what `keyOf` gives of its item, so that one that
// leaves takes its own element with it and the focus stays where it was.
// Rows given more height than they need share it, so that none is left
// empty at the foot. With `short`, for a place that has a height of its own,
// each row has an equal share of that height, whatever it holds, so that no
// row's words move the rows under it: the share is a room for the row's own
// words, which end where it does, by the theme's `line-clamp-room`.
const props = withDefaults(defineProps<{
  items: readonly T[]
  keyOf: (item: T, index: number) => string | number
  as?: 'ul' | 'ol'
  most?: number
  rest?: string
  short?: boolean
  class?: HTMLAttributes['class']
}>(), {
  as: 'ul',
})
const emit = defineEmits<{ more: [] }>()
defineSlots<{ default: (given: { item: T }) => unknown }>()

const shown = computed(() => props.items.slice(0, props.most))
</script>

<template>
  <div
    data-slot="block-rows"
    :class="cn('flex flex-auto flex-col divide-y divide-border-subtle px-4', props.class)"
  >
    <ItemGroup :as="as" :class="short ? 'min-h-0 flex-1 *:min-h-0 *:flex-1 *:[container-type:size]' : 'flex-auto *:flex-auto'">
      <template v-for="(item, index) in shown" :key="keyOf(item, index)">
        <slot :item="item" />
      </template>
    </ItemGroup>
    <!-- It stands over whatever covers the card the block is in, as a row
         that can be pressed does. -->
    <button
      v-if="shown.length < items.length"
      data-slot="block-more"
      type="button"
      class="relative z-2 flex min-h-11 w-full shrink-0 items-center justify-between gap-3 text-left text-control font-medium after:absolute after:inset-y-0.5 after:-inset-x-2.5 after:rounded-xl after:transition-colors hover:after:bg-accent focus-visible:outline-none focus-visible:after:outline-3 focus-visible:after:-outline-offset-3 focus-visible:after:outline-ring active:after:bg-pressed motion-reduce:after:transition-none"
      @click="emit('more')"
    >
      {{ rest }}
      <span class="grid size-face place-items-center text-muted-foreground"><ChevronRightIcon class="size-icon" aria-hidden="true" /></span>
    </button>
  </div>
</template>
