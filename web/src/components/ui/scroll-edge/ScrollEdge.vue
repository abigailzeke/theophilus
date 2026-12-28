<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'

// The ground beneath what floats over a scrolling view's edge, its upper one
// or, by `edge`, its lower: a fade, the page's own ground, whole at the edge,
// where nothing of what passes is seen, and less of it by the same step at
// every point away from it, down to none at the inner side of the part it is
// placed in, which it fills. It is one rule, turned over. It blurs nothing: a
// blur hides a letter as well at the inner side as at the edge, and would hold
// the fade at one strength. Where the page is drawn to a phone's own edges, the
// part reaches as far, and the fade begins at the screen's edge: behind the
// clock at the one, and behind the home indicator at the other.
// Where the theme has the ground solid, it is whole as far as what floats there
// reaches, and gives way in the theme's top-foot, the room beyond that.
const props = withDefaults(defineProps<{ edge?: 'top' | 'bottom', class?: HTMLAttributes['class'] }>(), { edge: 'top' })

// Away from each edge, written whole, as Tailwind reads a class.
const AWAY = { top: 'bg-linear-to-b', bottom: 'bg-linear-to-t' }
</script>

<template>
  <div
    data-slot="scroll-edge"
    :data-edge="edge"
    aria-hidden="true"
    :class="cn('pointer-events-none absolute inset-0 -z-1', AWAY[edge], 'from-background to-transparent solid:from-[calc(100%-var(--spacing-top-foot))]', props.class)"
  />
</template>
