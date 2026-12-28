<script setup lang="ts">
// The kit's block of a list, the rows of a panel's card, in each of its
// states, each in an element named kit-<part>-<state>. Its words are
// placeholders. e2e/kit/block-list.mjs drives it.
import { FileIcon, FileTextIcon, FileXIcon, ImageIcon } from '@lucide/vue'
import { ref } from 'vue'
import { BlockList, type BlockItem } from '@/components/ui/block'
import { Card } from '@/components/ui/card'

const LONG = 'long'.repeat(24)

// The picture the stub serves to the drive, and one that cannot be loaded.
const PICTURE = '/api/outputs/block-picture.svg'
const NONE = 'data:image/png;base64,AAAA'

// How often the row that counts the rest was pressed.
const more = ref(0)

// Things that lead somewhere, and one that is lost, each known by its key; and
// what was said of them, in order, by their keys. A new one comes above them
// when the drive says so, by an event on what holds them.
const thing = (key: string, given: Partial<BlockItem> = {}): BlockItem => ({ key, title: `The ${key}`, facts: 'Its facts', href: `/api/outputs/${key}`, ...given })
const FILES = [
  thing('first', { picture: PICTURE }),
  thing('second', { icon: FileTextIcon, note: 'Its note' }),
  thing('third', { icon: FileXIcon, href: null, lost: true, facts: 'Why it leads nowhere, which may be a sentence of more than one line.' }),
  thing('fourth', { icon: ImageIcon, error: 'What a press on it could not do.' }),
  thing('longest', { title: LONG, note: LONG, facts: LONG, icon: FileIcon, error: LONG }),
]
const files = ref(FILES)
const said = ref<string[]>([])
function open(event: MouseEvent, { key }: BlockItem) {
  event.preventDefault()
  said.value.push(`open ${key}`)
}
</script>

<template>
  <div class="mx-auto flex max-w-column flex-col gap-3 px-4 py-8">
    <h2 class="text-xl font-semibold">block, list</h2>
    <div data-testid="kit-block-list-titles" class="p-2"><Card><BlockList :items="[{ title: 'A thing' }, { title: 'Another thing' }]" /></Card></div>
    <div data-testid="kit-block-list-facts" class="p-2"><Card><BlockList :items="[{ title: 'A thing', facts: 'Its facts · 1' }, { title: 'Another thing', facts: 'Its facts · 2' }, { title: 'A third', facts: 'Its facts · 3' }]" /></Card></div>
    <div data-testid="kit-block-list-notes" class="p-2"><Card><BlockList :items="[{ title: 'A thing', note: 'Its note, a line of its own', facts: 'Its facts' }, { title: 'Another thing', note: 'Its note alone' }]" /></Card></div>
    <div data-testid="kit-block-list-pictures" class="p-2"><Card><BlockList :items="[{ title: 'A thing', facts: 'Its facts · 1', picture: PICTURE }, { title: 'Another thing', facts: 'Its picture cannot be loaded', picture: NONE }, { title: 'A third', facts: 'It has none' }]" /></Card></div>
    <div data-testid="kit-block-list-tones" class="p-2"><Card><BlockList :items="[{ title: 'A thing', facts: 'Well', tone: 'good' }, { title: 'Another thing', note: 'Its note', facts: 'On its way', tone: 'waiting' }, { title: 'A third', facts: 'Wants something', tone: 'wanting' }, { title: 'A fourth', facts: 'Failed', tone: 'wrong' }, { title: 'A fifth, of no state' }]" /></Card></div>
    <div data-testid="kit-block-list-files" class="p-2" :data-said="said.join(', ')" @kit-come="files = [thing('new', { icon: FileTextIcon }), ...FILES]"><Card><BlockList :items="files" @open="open" @ready="({ key }) => said.push(`ready ${key}`)" /></Card></div>
    <div data-testid="kit-block-list-part" class="p-2" :data-more="more"><Card><BlockList :items="[{ title: 'A thing' }, { title: 'Another thing' }, { title: 'A third' }]" :most="2" rest="1 more" @more="more += 1" /></Card></div>
    <div data-testid="kit-block-list-short" class="p-2"><Card class="h-105"><BlockList short :items="[{ title: 'A thing', note: 'Its note', facts: 'Its facts' }, { title: 'Another thing', facts: 'Its facts', tone: 'waiting' }, { title: 'A third', picture: PICTURE }, { title: LONG, note: LONG, facts: LONG }, { title: LONG, facts: LONG }, { title: LONG }]" /></Card></div>
    <div data-testid="kit-block-list-long" class="p-2"><Card><BlockList :items="[{ title: LONG, note: LONG, facts: LONG }]" /></Card></div>
  </div>
</template>
