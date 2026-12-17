<script setup lang="ts">
import type { CollapsibleTriggerProps } from 'reka-ui'
import type { HTMLAttributes } from 'vue'
import { ChevronDownIcon } from '@lucide/vue'
import { reactiveOmit } from '@vueuse/core'
import { cn } from '@/lib/utils'
import { CollapsibleTrigger } from 'reka-ui'

// A's trigger ends in its chevron, down while closed and up while open.
// With as-child the child is the trigger, and draws its own.
const props = defineProps<CollapsibleTriggerProps & { class?: HTMLAttributes['class'] }>()

const delegatedProps = reactiveOmit(props, 'class')
</script>

<template>
  <CollapsibleTrigger
    data-slot="collapsible-trigger"
    v-bind="delegatedProps"
    :class="cn('inline-flex items-center gap-1 group/collapsible-trigger', props.class)"
  >
    <slot />
    <ChevronDownIcon
      v-if="!asChild"
      aria-hidden="true"
      class="size-icon-sm shrink-0 transition-transform motion-reduce:transition-none group-data-[state=open]/collapsible-trigger:rotate-180"
    />
  </CollapsibleTrigger>
</template>
