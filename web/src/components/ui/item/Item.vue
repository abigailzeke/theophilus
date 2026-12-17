<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'
import { itemVariants } from '.'

// A row of an ItemGroup's list.
const props = defineProps<{
  class?: HTMLAttributes['class']
}>()
</script>

<template>
  <li
    data-slot="item"
    :class="cn(itemVariants(), props.class)"
  >
    <slot />
  </li>
</template>
