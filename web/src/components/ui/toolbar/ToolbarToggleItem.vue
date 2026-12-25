<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { ToolbarToggleItem } from 'reka-ui'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

// One of a ToolbarToggleGroup's, by its `value`: a round Button with a mark
// alone, named by aria-label, whose face is filled with the green while it is
// the one that is on.
const props = defineProps<{
  value: string
  class?: HTMLAttributes['class']
}>()
</script>

<template>
  <ToolbarToggleItem :value="value" as-child>
    <Button
      type="button"
      size="round"
      :class="cn('data-[state=on]:text-primary-foreground data-[state=on]:before:border-primary-edge data-[state=on]:before:bg-primary data-[state=on]:hover:before:bg-primary-hover', props.class)"
    >
      <slot />
    </Button>
  </ToolbarToggleItem>
</template>
