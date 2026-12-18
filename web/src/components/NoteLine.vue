<script setup lang="ts">
// NoteLine: one small line in the conversation, reporting the outcome of a
// permission request or of a retried unsaved session. It is the App's own
// note, as A draws one: outlined, centred and sealed, never beside a
// portrait; a request refused or withdrawn is in its warning's amber.
import type { Note } from '../lib/store'
import { grantWords, joined } from '../lib/grants'
import { NOTE } from './note'
import { W } from '../lib/words'
import AppSeal from './AppSeal.vue'
import VisibleText from './VisibleText'
import WordsText from './WordsText'

defineProps<{ note: Note }>()
</script>

<template>
  <div data-testid="note-line" :class="[NOTE.box, 'my-3', note.refused ? 'text-warning' : 'text-muted-foreground']">
    <p data-testid="note-says" :class="NOTE.says">
      <AppSeal :class="[NOTE.seal, note.refused && 'text-warning']" />{{ note.lead }}<template v-if="note.doing.length">: <WordsText :words="note.doing" />.</template>
      <template v-if="note.saved.length">{{ ` ${W.settled.saved}: ` }}<WordsText :words="joined(note.saved.map(grantWords))" />.</template>
    </p>
    <code v-if="note.thing" class="block max-w-full truncate font-mono text-xs" :class="note.refused ? 'text-warning' : 'text-foreground'"><VisibleText :text="note.thing" ascii one-line /></code>
  </div>
</template>
