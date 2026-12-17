<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'

const props = defineProps<{
  class?: HTMLAttributes['class']
}>()
</script>

<template>
  <div
    data-slot="item-title"
    :class="cn('text-base leading-5 font-semibold font-heading wrap-anywhere', props.class)"
  >
    <slot />
  </div>
</template>
