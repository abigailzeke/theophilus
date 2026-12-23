<script setup lang="ts">
import { ref, watch } from 'vue'

// A file's picture, small, in a row of a block, for the eye alone, on a
// ground that keeps its place before it comes, and where it could not be
// loaded. Such a one is tried again as `of`, the rows it was given with,
// are given again.
const props = defineProps<{
  src: string
  of: unknown
}>()

const isLost = ref(false)
watch(() => props.of, () => isLost.value = false)
</script>

<template>
  <span data-slot="block-picture" aria-hidden="true" class="size-10 shrink-0 overflow-hidden rounded-sm bg-muted">
    <img v-if="!isLost" :src="src" alt="" decoding="async" class="size-full object-cover" @error="isLost = true">
  </span>
</template>
