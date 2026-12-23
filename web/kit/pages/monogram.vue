<script setup lang="ts">
// The kit's Monogram, in its own size and another, each in an element named
// kit-monogram-<state>. Its names are made up. e2e/kit/monogram.mjs drives
// it.
import { Monogram } from '@/components/ui/monogram'
</script>

<template>
  <div class="mx-auto flex max-w-column flex-col gap-3 px-4 py-8">
    <h2 class="text-xl font-semibold">monogram</h2>
    <div class="flex flex-wrap items-center gap-3">
      <span data-testid="kit-monogram-two" class="p-1"><Monogram name="Casa Lucerna" /></span>
      <span data-testid="kit-monogram-one" class="p-1"><Monogram name="Nina" /></span>
      <span data-testid="kit-monogram-many" class="p-1"><Monogram name="“Élan” (the walking club of Oltrarno)" /></span>
      <span data-testid="kit-monogram-none" class="p-1"><Monogram name="***" /></span>
      <span data-testid="kit-monogram-sized" class="p-1"><Monogram name="Casa Lucerna" class="size-16 bg-background" /></span>
    </div>
  </div>
</template>
