<script setup lang="ts">
// ConversationFacts: what the conversation runs on, in the row under
// MessageComposer's text: the model, as text rather than a control, then
// the context usage with its bar and percentage. From half the context the
// bar is amber, as "Update now" is at the top.
import { computed } from 'vue'
import { store } from '../app'
import { contextHalf } from '../lib/context'
import { W } from '../lib/words'
import ContextBar from './ContextBar.vue'

const state = store.state
const half = computed(() => contextHalf(state.context))
</script>

<template>
  <div class="facts" :class="{ 'context-half': half }">
    <span v-if="state.model" class="facts-model"><span class="visually-hidden">{{ W.top.model }}: </span><bdi>{{ state.model }}</bdi></span>
    <ContextBar class="facts-context" :numbers="state.context" :label="W.top.context" />
  </div>
</template>
