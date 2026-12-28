<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'

// A pane of glass that is written on, over a view that passes beneath it, as
// the message box is: the capsule's glass, thicker, since its words are many
// and not all of them are the ink. Over any content, black in light and white in
// dark among it, the theme's ink holds 4.5 to 1 on it, and so do its quiet words
// in the theme's glass-quiet, where the quiet grey of a card would not. Its edge
// is the capsule's, and while a field in it has the focus a line of the ink
// stands inside that; where the edge is a line itself, with forced colours or
// where the user asks for more contrast, it grows inwards to three times its
// width. What stands in it draws itself as its caller asks: a control that fills
// itself, as the one that sends does, beside others that have the glass for their
// ground. Those take under the pointer the wash of every control on a page's
// ground, since more light is not seen on a glass that is as pale as this.
const props = defineProps<{ class?: HTMLAttributes['class'] }>()

const LINE_WHILE_WRITTEN_IN = 'has-[textarea:focus]:inset-ring has-[textarea:focus]:inset-ring-foreground/65 forced-colors:has-[textarea:focus]:outline-3 forced-colors:has-[textarea:focus]:-outline-offset-3 contrast-more:has-[textarea:focus]:outline-3 contrast-more:has-[textarea:focus]:-outline-offset-3'
</script>

<template>
  <div
    data-slot="glass-pane"
    :class="cn('bg-glass-thick/glass-thick text-foreground shadow-glass backdrop-blur-glass backdrop-saturate-180 forced-colors:outline forced-colors:-outline-offset-1 contrast-more:outline contrast-more:-outline-offset-1 contrast-more:outline-foreground [--color-glass-hover:var(--color-accent)]', LINE_WHILE_WRITTEN_IN, props.class)"
  >
    <slot />
  </div>
</template>
