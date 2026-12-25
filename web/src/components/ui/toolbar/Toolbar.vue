<script setup lang="ts">
import type { ToolbarRootProps } from 'reka-ui'
import type { HTMLAttributes } from 'vue'
import { reactiveOmit } from '@vueuse/core'
import { cn } from '@/lib/utils'
import { ToolbarRoot } from 'reka-ui'

// A bar of controls that act on one thing, which its caller names by
// aria-label. It is one stop of the Tab key, and the arrows go along it from
// each control to the next, one that is held by aria-disabled among them, and
// from its end round to its start.
const props = withDefaults(defineProps<ToolbarRootProps & { class?: HTMLAttributes['class'] }>(), { loop: true })

const delegatedProps = reactiveOmit(props, 'class')
</script>

<template>
  <ToolbarRoot
    data-slot="toolbar"
    v-bind="delegatedProps"
    :class="cn('min-w-0', props.class)"
  >
    <slot />
  </ToolbarRoot>
</template>
