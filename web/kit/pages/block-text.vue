<script setup lang="ts">
// The kit's block of text, one line of a panel's card, in each of its
// states, each in an element named kit-<part>-<state>. Its words are
// placeholders. e2e/kit/block-text.mjs drives it.
import { BlockText } from '@/components/ui/block'
import { Card } from '@/components/ui/card'

const LONG = `A line whose words run on past the width of a phone's window, and wrap, with one word of no break in it: ${'long'.repeat(20)}`
</script>

<template>
  <div class="mx-auto flex max-w-column flex-col gap-3 px-4 py-8">
    <h2 class="text-xl font-semibold">block, text</h2>
    <div data-testid="kit-block-text-line" class="p-2"><Card><BlockText text="A line of text." /></Card></div>
    <div data-testid="kit-block-text-two" class="p-2"><Card><BlockText text="A line of text." /><BlockText text="Another, in a block of its own." /></Card></div>
    <div data-testid="kit-block-text-long" class="p-2"><Card><BlockText :text="LONG" /></Card></div>
  </div>
</template>
