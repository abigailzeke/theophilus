<script setup lang="ts">
// NoteLine: one small line in the conversation, reporting the outcome of a
// permission request or of a retried unsaved session: the App's own note,
// in its warning's amber when a request was refused or withdrawn, with the
// command it was about under it.
import type { Note } from '../lib/store'
import { grantWords, joined } from '../lib/grants'
import { W } from '../lib/words'
import AppNote from './AppNote.vue'
import VisibleText from './VisibleText'
import WordsText from './WordsText'

defineProps<{ note: Note }>()
</script>

<template>
  <AppNote data-testid="note-line" class="my-3" :tone="note.refused ? 'warning' : 'plain'" says="note-says"
    >{{ note.lead }}<template v-if="note.doing.length">: <WordsText :words="note.doing" />.</template
    ><template v-if="note.saved.length">{{ ` ${W.settled.saved}: ` }}<WordsText :words="joined(note.saved.map(grantWords))" />.</template>
    <template #after>
      <code v-if="note.thing" class="block max-w-full truncate font-mono text-xs" :class="note.refused ? 'text-warning' : 'text-foreground'"><VisibleText :text="note.thing" ascii one-line /></code>
    </template>
  </AppNote>
</template>
