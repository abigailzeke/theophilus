<script setup lang="ts">
// One thing quoted in the message box (QuotedItem), as it stands on the box's
// pane of glass in each of its states, each in an element named kit-quoted-item-<state>:
// a question, with an answer suggested, with none and with one; about a file
// that opens, about a picture, which may be lost, and about one that is gone; at
// its longest; and a thing that asks nothing. What each says is done to it, as
// the message box does it (lib/quoted.ts), and kept in data-said. Its words are
// placeholders. e2e/kit/quoted-item.mjs drives it.
import { reactive } from 'vue'
import QuotedItem from '@/components/QuotedItem.vue'
import { GlassPane } from '@/components/ui/glass'
import type { Quoted, QuotedFile } from '@/lib/quoted'

const LINE = `A line of as many words as one may have, ${'and then some more words of it, '.repeat(6)}`.slice(0, 199).trimEnd()
const LONG = 'long'.repeat(50)
// The picture the stub serves to the drive, and one that cannot be loaded.
const PICTURE = '/api/outputs/block-picture.svg'
const NONE = 'data:image/png;base64,AAAA'

const file: QuotedFile = { name: 'a-file.md', path: 'a-file.md', mediaType: 'text/markdown', bytes: 120, changed: null, picture: null }
const picture: QuotedFile = { ...file, name: 'a-map.png', path: 'a-map.png', mediaType: 'image/png', picture: PICTURE }
const gone: Partial<QuotedFile> = { mediaType: null, bytes: null }
const one = (more: Partial<Quoted> = {}): Quoted => ({ panel: 'one', number: 1, revision: 1, words: 'A question?', file: null, asks: { suggestion: 'A suggestion' }, answer: '', accepted: null, ...more })

const states = reactive<Record<string, Quoted[]>>({
  'suggested': [one()],
  'bare': [one({ asks: { suggestion: null } })],
  'answered': [one({ answer: 'An answer, and more of it' })],
  'files': [one({ file }), one({ number: 2, file: picture }), one({ number: 3, file: { ...picture, picture: NONE } }), one({ number: 4, asks: { suggestion: null }, file })],
  'gone': [one({ file: { ...file, ...gone } }), one({ number: 2, file: { ...file, ...gone, name: LONG } })],
  'long': [one({ words: LINE, asks: { suggestion: LINE }, file }), one({ number: 2, words: LONG, asks: { suggestion: LONG } })],
  'asks-nothing': [one({ words: 'A thing that asks nothing', asks: null, file })],
})
const said = reactive<Record<string, string[]>>({})
const hear = (state: string, what: string) => void (said[state] = [...(said[state] ?? []), what])
</script>

<template>
  <div class="mx-auto flex max-w-column flex-col gap-3 px-4 py-8">
    <h2 class="text-xl font-semibold">quoted item</h2>
    <div v-for="(items, state) in states" :key="state" :data-testid="`kit-quoted-item-${state}`" class="p-2" :data-said="(said[state] ?? []).join(' | ')">
      <GlassPane class="rounded-composer">
        <QuotedItem
          v-for="item in items"
          :key="item.number"
          :item="item"
          agent="Somebody"
          @answer="(words) => (item.answer = words)"
          @accept="hear(String(state), `accept ${item.number}`), (item.answer = item.asks!.suggestion!)"
          @remove="(byKey) => hear(String(state), `remove ${item.number}${byKey ? ' by a key' : ''}`)"
          @view="(opened) => hear(String(state), `view ${opened.name}`)"
          @read="(opened) => hear(String(state), `read ${opened.name}`)"
        />
      </GlassPane>
    </div>
  </div>
</template>
