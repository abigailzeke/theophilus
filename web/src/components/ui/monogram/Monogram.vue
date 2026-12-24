<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { computed } from 'vue'
import { cn } from '@/lib/utils'

// Someone, by the first letters of the first two words of their name, in a
// circle whose size is the caller's and whose letters follow it. Never
// their picture, which would be fetched from elsewhere. It is for the eye
// alone: the name stands beside it.
const props = defineProps<{
  name: string
  class?: HTMLAttributes['class']
}>()

// A word's first letter or figure, with the marks written on it, past
// whatever else it begins with, as a quotation mark or a bracket.
const FIRST = /[\p{L}\p{N}]\p{M}*/u
const letters = computed(() => props.name.split(/\s+/).map((word) => FIRST.exec(word)?.[0]).filter(Boolean).slice(0, 2).join('').toLocaleUpperCase())
</script>

<template>
  <span
    data-slot="monogram"
    aria-hidden="true"
    :class="cn('@container grid size-10 shrink-0 place-items-center rounded-full bg-sunken font-heading font-semibold text-muted-foreground', props.class)"
  >
    <span class="text-[36cqw] leading-none">{{ letters }}</span>
  </span>
</template>
