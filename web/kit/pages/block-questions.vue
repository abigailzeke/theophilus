<script setup lang="ts">
// The kit's block of questions, the rows of a panel's card, in each of its
// states, each in an element named kit-<part>-<state>. Its words are
// placeholders. e2e/kit/block-questions.mjs drives it.
import { reactive, ref } from 'vue'
import { BlockQuestions, type BlockQuestion } from '@/components/ui/block'
import { Card } from '@/components/ui/card'

const LONG = 'long'.repeat(50)
const LINE = `A line of as many words as one may have, ${'and then some more words of it, '.repeat(6)}`.slice(0, 199).trimEnd()

// The picture the stub serves to the drive, and one that cannot be loaded.
const PICTURE = '/api/outputs/block-picture.svg'
const NONE = 'data:image/png;base64,AAAA'

const suggestion = { by: 'Somebody suggests:', words: 'A suggestion', stop: '.', why: 'Its reason, which is a sentence.' }
const reason = { by: 'Somebody says:', words: 'A reason alone, which is a sentence.' }
const one = (number: number, given: Partial<BlockQuestion> = {}): BlockQuestion => ({ number, says: 'To answer:', question: 'A question?', ...given })
const review: Partial<BlockQuestion> = { says: 'To review:' }
const comment: Partial<BlockQuestion> = { says: 'To comment:' }
const reply = 'Reply: A question?'
const quoted: Partial<BlockQuestion> = { reply, state: 'quoted', stands: 'Where it stands' }
const answered: Partial<BlockQuestion> = { reply, state: 'answered', stands: 'That it is answered' }

// What was pressed, in order; and a block whose first question leaves it
// when the drive says so, by an event on what holds it.
const pressed = reactive<string[]>([])
const leaving = ref([one(1, { reply, suggestion }), one(2, { reply, suggestion }), one(3, { reply, suggestion })])
</script>

<template>
  <div class="mx-auto flex max-w-column flex-col gap-3 px-4 py-8">
    <h2 class="text-xl font-semibold">block, questions</h2>
    <div data-testid="kit-block-questions-asks" class="p-2"><Card><BlockQuestions :items="[one(1, { suggestion }), one(2, { ...review, suggestion: { ...suggestion, why: null }, file: 'another-file.md' }), one(3, { ...comment, file: 'a-file.md' }), one(4, { ...comment, reason, file: 'a-file.md' })]" /></Card></div>
    <div data-testid="kit-block-questions-bare" class="p-2"><Card><BlockQuestions :items="[one(1)]" /></Card></div>
    <div data-testid="kit-block-questions-pictures" class="p-2"><Card><BlockQuestions :items="[one(1, { ...review, suggestion, file: 'a-map.png', picture: PICTURE }), one(2, { ...review, file: 'a-picture.png', picture: NONE }), one(3, { ...comment, file: 'a-file.md' })]" /></Card></div>
    <div data-testid="kit-block-questions-replies" class="p-2" :data-pressed="pressed.join(' ')"><Card><BlockQuestions :items="[one(1, { reply, suggestion }), one(2, { reply }), one(3, { ...quoted, suggestion }), one(4, { ...answered, suggestion }), one(5, { reply }), one(6, answered)]" :most="4" rest="1 more" @reply="(number) => pressed.push(String(number))" @more="pressed.push('more')" /></Card></div>
    <div data-testid="kit-block-questions-short" class="p-2"><Card class="h-105"><BlockQuestions short :items="[one(1, { reply, suggestion }), one(2, { ...review, reply, suggestion, file: 'a-map.png', picture: PICTURE }), one(3, { ...comment, reply, reason, file: 'a-file.md' }), one(4, { reply, reason }), one(5, quoted), one(6, answered)]" /></Card></div>
    <div data-testid="kit-block-questions-leaving" class="p-2" @kit-leave="leaving = leaving.slice(1)"><Card><BlockQuestions :items="leaving" /></Card></div>
    <div data-testid="kit-block-questions-long" class="p-2"><Card><BlockQuestions :items="[one(1, { ...review, question: LINE, suggestion: { by: `${LINE} suggests:`, words: LINE, stop: '.', why: LINE }, file: LINE, picture: PICTURE }), one(2, { ...comment, question: LONG, suggestion: { by: 'Somebody suggests:', words: LONG, stop: '.', why: LONG }, file: LONG }), one(3, { ...comment, reason: { by: 'Somebody says:', words: LONG }, file: LONG, picture: PICTURE }), one(4, { reply, question: LINE })]" /></Card></div>
    <div data-testid="kit-block-questions-long-short" class="p-2"><Card class="h-40"><BlockQuestions short :items="[one(1, { reply, question: LINE, suggestion: { by: 'Somebody suggests:', words: LINE, stop: '.' } }), one(2, { question: LONG, file: LONG })]" /></Card></div>
  </div>
</template>
