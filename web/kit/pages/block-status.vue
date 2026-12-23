<script setup lang="ts">
// The kit's block of a status, how something stands in a panel's card, in
// each of its tones and with a second line, each in an element named
// kit-<part>-<state>. Its words are placeholders. e2e/kit/block-status.mjs
// drives it.
import { BlockStatus } from '@/components/ui/block'
import { Card } from '@/components/ui/card'

const LONG = `A state of more words than its line holds, which wrap inside its badge, one of them of no break: ${'long'.repeat(16)}`
</script>

<template>
  <div class="mx-auto flex max-w-column flex-col gap-3 px-4 py-8">
    <h2 class="text-xl font-semibold">block, status</h2>
    <div data-testid="kit-block-status-good" class="p-2"><Card><BlockStatus label="A thing" tone="good" text="Well" /></Card></div>
    <div data-testid="kit-block-status-waiting" class="p-2"><Card><BlockStatus label="A thing" tone="waiting" text="On its way" /></Card></div>
    <div data-testid="kit-block-status-wanting" class="p-2"><Card><BlockStatus label="A thing" tone="wanting" text="Wants something" /></Card></div>
    <div data-testid="kit-block-status-wrong" class="p-2"><Card><BlockStatus label="A thing" tone="wrong" text="Failed" /></Card></div>
    <div data-testid="kit-block-status-pairs" class="p-2"><Card><BlockStatus label="A thing" tone="good" text="Well" :pairs="[{ name: 'Changes again', value: 'A day at a time' }]" /></Card></div>
    <div data-testid="kit-block-status-line" class="p-2"><Card><BlockStatus label="A thing" tone="wanting" text="Wants something" line="Where to give it." /></Card></div>
    <div data-testid="kit-block-status-long" class="p-2"><Card><BlockStatus label="A thing" tone="good" :text="LONG" /></Card></div>
  </div>
</template>
