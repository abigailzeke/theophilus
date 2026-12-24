<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { inject } from 'vue'
import { cn } from '@/lib/utils'
import { DIALOG } from '.'

// A dialog's title, by which the dialog is named, and which takes the
// focus as the dialog opens.
const props = defineProps<{
  class?: HTMLAttributes['class']
}>()

const dialog = inject(DIALOG)!
</script>

<template>
  <h2
    :id="dialog.titleId"
    :ref="(element) => (dialog.title.value = element as HTMLElement | null)"
    data-slot="dialog-title"
    tabindex="-1"
    :class="cn('font-heading text-xl font-semibold wrap-anywhere outline-none', props.class)"
  >
    <slot />
  </h2>
</template>
