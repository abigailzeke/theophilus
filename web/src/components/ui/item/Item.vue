<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import type { ItemVariants } from '.'
import { cn } from '@/lib/utils'
import { itemVariants } from '.'

// A row of an ItemGroup's list.
const props = defineProps<{
  align?: ItemVariants['align']
  class?: HTMLAttributes['class']
}>()
</script>

<template>
  <li
    data-slot="item"
    :class="cn(itemVariants({ align }), props.class)"
  >
    <slot />
  </li>
</template>
