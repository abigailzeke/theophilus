<script setup lang="ts">
// The kit's three dots, alone and in a tile of the agent's, beside a tile
// of one line, which takes their place. Each state is in an element named
// kit-typing-dots-<state>. Its words are placeholders, never the App's.
// e2e/kit/typing-dots.mjs drives it.
import AgentTile from '@/components/AgentTile.vue'
import { TypingDots } from '@/components/ui/typing-dots'
</script>

<template>
  <div class="mx-auto flex max-w-column flex-col gap-10 px-4 py-8">
    <section class="flex flex-col gap-3">
      <h2 class="text-xl font-semibold">typing dots</h2>
      <div data-testid="kit-typing-dots-default" class="flex flex-col gap-2 p-2">
        <TypingDots />
        <p class="text-xs text-muted-foreground">alone</p>
      </div>
      <div data-testid="kit-typing-dots-tile" class="flex flex-col items-start gap-2 p-2">
        <AgentTile first><TypingDots /></AgentTile>
        <AgentTile first>A line of words.</AgentTile>
        <p class="text-xs text-muted-foreground">in a tile, over a tile of one line</p>
      </div>
    </section>
  </div>
</template>
