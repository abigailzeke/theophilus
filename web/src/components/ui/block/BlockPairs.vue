<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import type { BlockPair } from '.'
import { cn } from '@/lib/utils'

// Names and their values, a line each: the name in grey, and its value at
// the line's end, or on a line of its own where the two do not fit in one.
const props = defineProps<{
  pairs: readonly BlockPair[]
  class?: HTMLAttributes['class']
}>()
</script>

<template>
  <dl
    data-slot="block-pairs"
    :class="cn('flex flex-col gap-1.5 px-4 py-3 text-sm', props.class)"
  >
    <div
      v-for="(pair, index) in pairs"
      :key="index"
      class="flex flex-wrap items-baseline justify-between gap-x-4"
    >
      <dt class="min-w-0 text-muted-foreground wrap-anywhere">
        <bdi>{{ pair.name }}</bdi>
      </dt>
      <dd class="ml-auto min-w-0 text-right wrap-anywhere tabular-nums">
        <bdi>{{ pair.value }}</bdi>
      </dd>
    </div>
  </dl>
</template>
