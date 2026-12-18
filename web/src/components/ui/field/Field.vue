<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import type { FieldVariants } from '.'
import { cn } from '@/lib/utils'
import { fieldVariants } from '.'

const props = withDefaults(defineProps<{
  class?: HTMLAttributes['class']
  orientation?: FieldVariants['orientation']
}>(), {
  orientation: 'vertical',
})
</script>

<template>
  <!-- No role, as the registry gives it one: a control with its label is
       named by the label, and several controls are a FieldSet. -->
  <div
    data-slot="field"
    :data-orientation="orientation"
    :class="cn(
      fieldVariants({ orientation }),
      props.class,
    )"
  >
    <slot />
  </div>
</template>
