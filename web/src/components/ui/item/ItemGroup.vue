<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'

// A list, as the boards draw one, its items split by hairlines. Its role
// is said again because VoiceOver drops a list drawn without markers.
const props = defineProps<{
  class?: HTMLAttributes['class']
}>()
</script>

<template>
  <ul
    role="list"
    data-slot="item-group"
    :class="cn('divide-y divide-border-subtle first:*:first:pt-0 group/item-group flex w-full flex-col', props.class)"
  >
    <slot />
  </ul>
</template>
