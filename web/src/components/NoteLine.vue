<script setup lang="ts">
// NoteLine: one small line in the conversation, reporting the outcome of a
// permission request or of a retried unsaved session.
import type { Note } from '../lib/store'
import { grantWords, joined } from '../lib/grants'
import { W } from '../lib/words'
import VisibleText from './VisibleText'
import WordsText from './WordsText'

defineProps<{ note: Note }>()
</script>

<template>
  <div data-testid="note-line" class="note" :class="{ 'note-refused': note.refused }">
    <p data-testid="note-says" class="note-says">
      {{ note.lead }}<template v-if="note.doing.length">: <WordsText :words="note.doing" />.</template>
      <template v-if="note.saved.length">{{ ` ${W.settled.saved}: ` }}<WordsText :words="joined(note.saved.map(grantWords))" />.</template>
    </p>
    <code v-if="note.thing" class="note-thing"><VisibleText :text="note.thing" ascii one-line /></code>
  </div>
</template>
