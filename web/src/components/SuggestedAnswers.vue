<script setup lang="ts">
// SuggestedAnswers: the answers the App suggests, under the agent's first
// message while it is the only one. The App's line beside its seal, then
// each answer as an outlined pill that wraps its words, centred, so that
// none reads as a message. Each is a button: a tap, a click, or Enter or
// Space emits its words (answerWith), to be put in MessageComposer with the
// caret at their end. Nothing is sent.
import { Button } from '@/components/ui/button'
import { W } from '../lib/words'
import AppSeal from './AppSeal.vue'
import { NOTE } from './note'

const emit = defineEmits<{ answerWith: [words: string] }>()
</script>

<template>
  <section data-testid="suggested-answers" class="mt-4 mb-2 flex w-full max-w-120 flex-col gap-2 self-center" :aria-label="W.suggest.label">
    <p data-testid="suggest-says" class="mb-1 text-center font-heading text-sm text-muted-foreground"><AppSeal :class="NOTE.seal" />{{ W.suggest.says }}</p>
    <Button v-for="answer in W.suggest.answers" :key="answer" variant="outline" type="button" class="bg-transparent py-2.5 text-center whitespace-normal" @click="emit('answerWith', answer)">
      {{ answer }}
    </Button>
  </section>
</template>
