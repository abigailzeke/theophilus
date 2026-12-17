<script setup lang="ts">
import type { CollapsibleTriggerProps } from 'reka-ui'
import type { HTMLAttributes } from 'vue'
import { reactiveOmit } from '@vueuse/core'
import { cn } from '@/lib/utils'
import { CollapsibleTrigger } from 'reka-ui'
import CollapsibleChevron from './CollapsibleChevron.vue'

// A's trigger: its words, then the chevron that turns as it opens, a
// control of the target's least height and width. A child given as the
// trigger lays itself out and places its own CollapsibleChevron: it is
// handed only the group the chevron turns by.
const props = defineProps<CollapsibleTriggerProps & { class?: HTMLAttributes['class'] }>()

const delegatedProps = reactiveOmit(props, 'class')
</script>

<template>
  <CollapsibleTrigger
    data-slot="collapsible-trigger"
    v-bind="delegatedProps"
    :class="cn('group/collapsible-trigger', !asChild && 'inline-flex min-h-target min-w-target items-center gap-2', props.class)"
  >
    <slot />
    <CollapsibleChevron v-if="!asChild" />
  </CollapsibleTrigger>
</template>
