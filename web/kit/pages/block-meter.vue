<script setup lang="ts">
// The kit's block of a meter, a share of something in a panel's card, in
// each of its states, each in an element named kit-<part>-<state>. Its
// words are placeholders. e2e/kit/block-meter.mjs drives it.
import { BlockMeter } from '@/components/ui/block'
import { Card } from '@/components/ui/card'

const PAIRS = [{ name: 'Begins again', value: 'A day at a time' }]
</script>

<template>
  <div class="mx-auto flex max-w-column flex-col gap-3 px-4 py-8">
    <h2 class="text-xl font-semibold">block, meter</h2>
    <div data-testid="kit-block-meter-none-spent" class="p-2"><Card><BlockMeter label="A part of it" :value="0" says="0%" /></Card></div>
    <div data-testid="kit-block-meter-under-one" class="p-2"><Card><BlockMeter label="A part of it" :value="0" :filled="1" says="Under 1%" /></Card></div>
    <div data-testid="kit-block-meter-pairs" class="p-2"><Card><BlockMeter label="A part of it" :value="37" says="37%" :pairs="PAIRS" /></Card></div>
    <div data-testid="kit-block-meter-full" class="p-2"><Card><BlockMeter label="A part of it" :value="100" says="100%" :pairs="PAIRS" /></Card></div>
  </div>
</template>
