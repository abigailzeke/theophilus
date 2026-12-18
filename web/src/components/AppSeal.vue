<script setup lang="ts">
// AppSeal: the App's own mark, an arch within an arch on a ground line,
// drawn beside the App's own words and never in a message, as A draws it:
// bare beside a line of words, or on its tile, a square of 40 in the App's
// edge, as the question and the request show it. It is decoration: the
// words beside it say whose they are.
//
// Bare, the mark fills its root, at the icon's size unless the caller's
// class gives another, as a note's line of small words takes the small
// icon; and the caller's class may give it a colour of the words' tone.
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'

const props = defineProps<{ tile?: boolean; class?: HTMLAttributes['class'] }>()
</script>

<template>
  <span
    data-testid="app-seal"
    :class="cn('shrink-0 text-app-mark', props.tile ? 'grid size-10 place-items-center rounded-md border border-app-edge' : 'inline-flex size-icon', props.class)"
    aria-hidden="true"
  >
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      stroke-width="1.75"
      stroke-linecap="round"
      stroke-linejoin="round"
      :class="props.tile ? 'size-icon' : 'size-full'"
      focusable="false"
    >
      <path d="M5 20.25V10.5a7 7 0 0 1 14 0v9.75" />
      <path d="M9.25 20.25V12a2.75 2.75 0 0 1 5.5 0v8.25" />
      <path d="M3 20.25h18" />
    </svg>
  </span>
</template>
