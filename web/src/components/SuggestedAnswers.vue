<script setup lang="ts">
// SuggestedAnswers: the answers the App suggests, under the agent's first
// message while it is the only one. A line in the App's own typeface, then
// each answer, square and full width, styled unlike a message. Each is a
// button: a tap, a click, or Enter or Space emits its words (answerWith),
// to be put in MessageComposer with the caret at their end. Nothing is
// sent.
import { W } from '../lib/words'

const emit = defineEmits<{ answerWith: [words: string] }>()
</script>

<template>
  <section data-testid="suggested-answers" class="suggest" :aria-label="W.suggest.label">
    <p data-testid="suggest-says" class="suggest-says">{{ W.suggest.says }}</p>
    <button v-for="answer in W.suggest.answers" :key="answer" class="suggest-answer" type="button" @click="emit('answerWith', answer)">
      {{ answer }}
    </button>
  </section>
</template>
