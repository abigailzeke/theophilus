<script setup lang="ts">
import type { PrimitiveProps } from 'reka-ui'
import type { HTMLAttributes } from 'vue'
import { reactiveOmit } from '@vueuse/core'
import { cn } from '@/lib/utils'
import { Primitive } from 'reka-ui'
import { provide } from 'vue'
import { GLASS } from '.'

// A capsule of glass for one control, or for a few side by side, over a
// view that passes beneath it: what passes is seen through it, blurred and
// tinted, or, where the theme has it solid, hidden by the tint alone. Its
// edge is a bright line along the top and a fine dark one all round, and,
// with forced colours, which draw no shadow, or where the user asks for more
// contrast, a line in the text's colour. It is as tall as a control's
// target, or as what it holds where large text makes that taller, and round
// at its ends. Over any content, black in light and white in dark among it,
// the theme's ink holds 4.5 to 1 on it, and a control's mark 3 to 1.
const props = withDefaults(defineProps<PrimitiveProps & {
  class?: HTMLAttributes['class']
}>(), {
  as: 'div',
})

const delegatedProps = reactiveOmit(props, 'class')

provide(GLASS, true)

// What brings colours of its own onto the glass, in those that hold there
// whatever passes: a spinner turns in the ink, and the niche, the circle of
// an initial, is filled with the green that words are drawn in, its initial
// in the page's ground.
const HELD_THERE = '[--color-meter-track:--alpha(currentcolor/20%)] [--color-meter:currentcolor] [--color-niche-top:var(--color-primary-text)] [--color-niche-bottom:var(--color-primary-text)] [--color-niche-foreground:var(--color-background)]'
</script>

<template>
  <Primitive
    data-slot="glass"
    v-bind="delegatedProps"
    :class="cn('flex min-h-target w-fit max-w-full min-w-0 items-center rounded-control bg-glass/glass shadow-glass backdrop-blur-glass backdrop-saturate-180 forced-colors:outline forced-colors:-outline-offset-1 contrast-more:outline contrast-more:-outline-offset-1 contrast-more:outline-foreground', HELD_THERE, props.class)"
  >
    <slot />
  </Primitive>
</template>
