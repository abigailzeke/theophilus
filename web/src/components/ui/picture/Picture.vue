<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { FileTextIcon } from '@lucide/vue'
import { ref, watch } from 'vue'
import { cn } from '@/lib/utils'

// A file's picture, cut to fill the place its caller's class gives it, on a
// ground that keeps that place before it comes. Where it cannot be loaded
// that ground stands alone, or, with `marksLost`, under a file's icon in its
// middle, until the picture is another or what it was read with, `of`, is
// read again. It is for the eye alone: the file's name stands beside it.
const props = defineProps<{
  src: string
  of: unknown
  marksLost?: boolean
  class?: HTMLAttributes['class']
}>()

const isLost = ref(false)
watch([() => props.src, () => props.of], () => isLost.value = false)
</script>

<template>
  <span
    data-slot="picture"
    aria-hidden="true"
    :class="cn('relative grid place-items-center overflow-hidden bg-muted text-muted-foreground', props.class)"
  >
    <img v-if="!isLost" :src="src" alt="" decoding="async" class="absolute inset-0 size-full object-cover" @error="isLost = true">
    <FileTextIcon v-else-if="marksLost" data-slot="picture-lost" class="size-icon" />
  </span>
</template>
