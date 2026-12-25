<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'

// What a dialog holds, which scrolls inside it when it is taller than the
// window leaves it, and moves nothing behind the dialog at its ends. What
// is kept from the eye in it is placed in it, never past the dialog's
// foot. Its height begins as that of what it holds: from a basis of 0%, as
// flex-1 has, WebKit gives it none, in a dialog that is itself as tall as
// what it holds.
const props = defineProps<{
  class?: HTMLAttributes['class']
}>()
</script>

<template>
  <div
    data-slot="dialog-body"
    :class="cn('relative min-h-0 flex-auto overflow-x-hidden overflow-y-auto overscroll-contain px-4 pb-6 md:px-6', props.class)"
  >
    <slot />
  </div>
</template>
