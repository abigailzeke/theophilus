<script setup lang="ts">
// AppSeal: the App's own mark, an arch within an arch on a ground line,
// drawn beside the App's own words and never in a message, as A draws it:
// bare beside a line of words, or on its tile, a square of 40 in the App's
// edge, as the question and the request show it. It is decoration: the
// words beside it say whose they are.
const props = defineProps<{ tile?: boolean }>()
</script>

<template>
  <span
    data-testid="app-seal"
    class="shrink-0 text-app-mark"
    :class="props.tile ? 'grid size-10 place-items-center rounded-md border border-app-edge' : 'inline-flex'"
    aria-hidden="true"
  >
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" class="size-icon" focusable="false">
      <path d="M5 20.25V10.5a7 7 0 0 1 14 0v9.75" />
      <path d="M9.25 20.25V12a2.75 2.75 0 0 1 5.5 0v8.25" />
      <path d="M3 20.25h18" />
    </svg>
  </span>
</template>
