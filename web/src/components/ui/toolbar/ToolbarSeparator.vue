<script setup lang="ts">
import type { ToolbarSeparatorProps } from 'reka-ui'
import type { HTMLAttributes } from 'vue'
import { reactiveOmit } from '@vueuse/core'
import { cn } from '@/lib/utils'
import { ToolbarSeparator } from 'reka-ui'

// A line between two groups of a Toolbar's controls, in the ink let through,
// so that it is seen on a Glass as well.
const props = defineProps<ToolbarSeparatorProps & { class?: HTMLAttributes['class'] }>()

const delegatedProps = reactiveOmit(props, 'class')
</script>

<template>
  <ToolbarSeparator
    data-slot="toolbar-separator"
    v-bind="delegatedProps"
    :class="cn('h-6 w-px shrink-0 bg-foreground/15', props.class)"
  />
</template>
