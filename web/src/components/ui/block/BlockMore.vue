<script setup lang="ts">
import { ChevronRightIcon } from '@lucide/vue'
import { ROW_SHADE } from '.'

// The last row of a block that is shown in part, a control: what is left out,
// in its slot. It stands over whatever covers the card the block is in, as a row
// that can be pressed does.
</script>

<template>
  <button
    data-slot="block-more"
    type="button"
    class="relative z-2 flex min-h-11 w-full shrink-0 items-center justify-between gap-3 text-left text-control font-medium after:-inset-x-2.5"
    :class="ROW_SHADE"
  >
    <slot />
    <span class="grid size-face place-items-center text-muted-foreground"><ChevronRightIcon class="size-icon" aria-hidden="true" /></span>
  </button>
</template>
