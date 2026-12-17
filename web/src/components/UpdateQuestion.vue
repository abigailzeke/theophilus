<script setup lang="ts">
// UpdateQuestion: the confirmation "Update now" asks first, shown in the
// footer in place of MessageComposer, on the App's own panel. It holds a
// heading, what updating does (with the agent's name), and two buttons:
// Cancel, first and focused, then "Update now". Escape acts as Cancel and
// changes nothing.
import { computed, onMounted } from 'vue'
import { W } from '../lib/words'

const props = defineProps<{ agent: string }>()
const emit = defineEmits<{ cancel: []; go: [] }>()

const says = computed(() => W.update.says(props.agent))

onMounted(() => document.getElementById('update-cancel')?.focus({ preventScroll: true }))
</script>

<template>
  <section
    id="update-question"
    class="update-question"
    role="dialog"
    aria-labelledby="update-question-title"
    aria-describedby="update-question-says"
    @keydown.esc.prevent="emit('cancel')"
  >
    <div class="update-question-body">
      <h2 id="update-question-title" class="update-question-title">{{ W.update.heading }}</h2>
      <p id="update-question-says" class="update-question-says">
        {{ says[0] }}<bdi v-if="props.agent">{{ props.agent }}</bdi>{{ says[1] }}
      </p>
    </div>
    <div class="update-question-answers">
      <button id="update-cancel" data-variant="outline" class="button" type="button" @click="emit('cancel')">{{ W.update.cancel }}</button>
      <button id="update-go" data-variant="default" class="button primary" type="button" @click="emit('go')">{{ W.update.go }}</button>
    </div>
  </section>
</template>
