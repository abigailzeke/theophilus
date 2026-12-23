<script setup lang="ts">
// The kit's block of a list, the rows of a panel's card, in each of its
// states, each in an element named kit-<part>-<state>. Its words are
// placeholders. e2e/kit/block-list.mjs drives it.
import { BlockList } from '@/components/ui/block'
import { Card } from '@/components/ui/card'

const LONG = 'long'.repeat(24)

// The picture the stub serves to the drive, and one that cannot be loaded.
const PICTURE = '/api/outputs/block-picture.svg'
const NONE = 'data:image/png;base64,AAAA'
</script>

<template>
  <div class="mx-auto flex max-w-column flex-col gap-3 px-4 py-8">
    <h2 class="text-xl font-semibold">block, list</h2>
    <div data-testid="kit-block-list-titles" class="p-2"><Card><BlockList :items="[{ title: 'A thing' }, { title: 'Another thing' }]" /></Card></div>
    <div data-testid="kit-block-list-facts" class="p-2"><Card><BlockList :items="[{ title: 'A thing', facts: 'Its facts · 1' }, { title: 'Another thing', facts: 'Its facts · 2' }, { title: 'A third', facts: 'Its facts · 3' }]" /></Card></div>
    <div data-testid="kit-block-list-notes" class="p-2"><Card><BlockList :items="[{ title: 'A thing', note: 'Its note, a line of its own', facts: 'Its facts' }, { title: 'Another thing', note: 'Its note alone' }]" /></Card></div>
    <div data-testid="kit-block-list-pictures" class="p-2"><Card><BlockList :items="[{ title: 'A thing', facts: 'Its facts · 1', picture: PICTURE }, { title: 'Another thing', facts: 'Its picture cannot be loaded', picture: NONE }, { title: 'A third', facts: 'It has none' }]" /></Card></div>
    <div data-testid="kit-block-list-long" class="p-2"><Card><BlockList :items="[{ title: LONG, note: LONG, facts: LONG }]" /></Card></div>
  </div>
</template>
