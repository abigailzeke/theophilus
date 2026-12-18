<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'

const props = defineProps<{
  class?: HTMLAttributes['class']
}>()
</script>

<template>
  <!-- A link in its words is A's: underlined in the link's green, under
       the pointer too, its box the 44 of the least target without moving
       the line of 20 it stands in. -->
  <p
    data-slot="item-description"
    :class="cn(
      'text-muted-foreground text-left text-sm font-normal wrap-anywhere [&>a]:-my-3 [&>a]:inline-block [&>a]:py-3 [&>a]:text-primary-text [&>a]:underline [&>a]:underline-offset-4',
      props.class,
    )"
  >
    <slot />
  </p>
</template>
