<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'

const props = defineProps<{
  class?: HTMLAttributes['class']
}>()
</script>

<template>
  <div
    data-slot="card-content"
    :class="cn('gap-4 px-4 py-5 md:p-6 flex flex-col', props.class)"
  >
    <slot />
  </div>
</template>
