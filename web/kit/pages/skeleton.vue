<script setup lang="ts">
// The kit's Skeleton, a line of it and a few, each in an element named
// kit-skeleton-<state>. e2e/kit/skeleton.mjs drives it.
import { Skeleton } from '@/components/ui/skeleton'
</script>

<template>
  <div class="mx-auto flex max-w-column flex-col gap-3 px-4 py-8">
    <h2 class="text-xl font-semibold">skeleton</h2>
    <div data-testid="kit-skeleton-line" class="p-2"><Skeleton class="h-4 w-28" /></div>
    <div data-testid="kit-skeleton-lines" class="flex flex-col gap-2 p-2"><Skeleton class="h-3 w-12" /><Skeleton class="h-8 w-24" /><Skeleton class="h-4 w-28" /></div>
    <div data-testid="kit-skeleton-narrow" class="w-16 p-2"><Skeleton class="h-4 w-28" /></div>
  </div>
</template>
