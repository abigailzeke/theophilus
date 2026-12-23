<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'

// A line of text, which wraps.
const props = defineProps<{
  text: string
  class?: HTMLAttributes['class']
}>()
</script>

<template>
  <p
    data-slot="block-text"
    :class="cn('px-4 py-3 text-sm wrap-anywhere', props.class)"
  >
    <bdi>{{ text }}</bdi>
  </p>
</template>
