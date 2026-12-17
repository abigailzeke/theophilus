<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'

const props = withDefaults(defineProps<{
  class?: HTMLAttributes['class']
  variant?: 'legend' | 'label'
}>(), {
  variant: 'legend',
})
</script>

<template>
  <legend
    data-slot="field-legend"
    :data-variant="variant"
    :class="cn('data-[variant=label]:mb-1.5 data-[variant=label]:font-label data-[variant=label]:text-label data-[variant=label]:tracking-label data-[variant=label]:font-medium data-[variant=legend]:mb-3 data-[variant=legend]:text-base data-[variant=legend]:font-semibold', props.class)"
  >
    <slot />
  </legend>
</template>
