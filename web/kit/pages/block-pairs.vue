<script setup lang="ts">
// The kit's block of pairs, names and their values in a panel's card, in
// each of its states, each in an element named kit-<part>-<state>. Its
// words are placeholders. e2e/kit/block-pairs.mjs drives it.
import { BlockPairs } from '@/components/ui/block'
import { Card } from '@/components/ui/card'

const LONG = 'long'.repeat(24)
</script>

<template>
  <div class="mx-auto flex max-w-column flex-col gap-3 px-4 py-8">
    <h2 class="text-xl font-semibold">block, pairs</h2>
    <div data-testid="kit-block-pairs-one" class="p-2"><Card><BlockPairs :pairs="[{ name: 'A name', value: '7' }]" /></Card></div>
    <div data-testid="kit-block-pairs-two" class="p-2"><Card><BlockPairs :pairs="[{ name: 'A name', value: 'Its value' }, { name: 'Another', value: 'The value of the other' }]" /></Card></div>
    <div data-testid="kit-block-pairs-long" class="p-2"><Card><BlockPairs :pairs="[{ name: 'A name', value: LONG }, { name: LONG, value: 'Its value' }]" /></Card></div>
  </div>
</template>
