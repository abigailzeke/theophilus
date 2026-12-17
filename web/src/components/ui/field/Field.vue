<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'

const props = defineProps<{
  class?: HTMLAttributes['class']
}>()
</script>

<template>
  <div
    role="group"
    data-slot="field"
    :class="cn(
      'gap-1.5 group/field flex w-full flex-col *:w-full [&>.sr-only]:w-auto',
      props.class,
    )"
  >
    <slot />
  </div>
</template>
