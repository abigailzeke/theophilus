<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'

// A row's own link: what an item says, as one link to where the row
// leads, from the row's start to its actions, at least the least target
// tall, its words in the text's colour and never underlined; the theme's
// ring drawn inside its edge, round the card's corners, when the keyboard
// focuses it, so that a card's edge and the rows round it leave the ring
// whole. Where it leads, how it opens and what a press does are its
// caller's, given as a link's attributes and handlers.
const props = defineProps<{
  class?: HTMLAttributes['class']
}>()
</script>

<template>
  <a
    data-slot="item-link"
    :class="cn('gap-3 flex min-h-target min-w-0 flex-1 items-center self-stretch rounded-card text-left text-foreground no-underline focus-visible:-outline-offset-3', props.class)"
  >
    <slot />
  </a>
</template>
