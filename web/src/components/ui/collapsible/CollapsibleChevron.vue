<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { ChevronDownIcon } from '@lucide/vue'
import { cn } from '@/lib/utils'

// A's chevron on what opens: down while the trigger it stands in is
// closed, turned up while it is open, by that trigger's group.
const props = defineProps<{
  class?: HTMLAttributes['class']
}>()
</script>

<template>
  <ChevronDownIcon
    data-slot="collapsible-chevron"
    aria-hidden="true"
    :class="cn('size-icon-sm shrink-0 transition-transform motion-reduce:transition-none group-data-[state=open]/collapsible-trigger:rotate-180', props.class)"
  />
</template>
