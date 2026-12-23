<script setup lang="ts">
// UpdateQuestion: the confirmation "Update now" asks first, shown in the
// footer in place of MessageComposer, as a raised card of the box's shape
// with the App's seal beside its words. It holds a heading, what updating
// does (with the agent's name), when the memory is next updated by itself,
// where that is known, as the memory line at the top counts it, and two
// buttons: Cancel, first and focused, then "Update now". Escape acts as
// Cancel and changes nothing.
import { computed, onMounted } from 'vue'
import { Button } from '@/components/ui/button'
import { store } from '../app'
import { useNow } from '../lib/clock'
import { nextWords } from '../lib/top'
import { W } from '../lib/words'
import AppSeal from './AppSeal.vue'

const props = defineProps<{ agent: string }>()
const emit = defineEmits<{ cancel: []; go: [] }>()

const says = computed(() => W.update.says(props.agent))
const now = useNow()
const next = computed(() => (store.state.memory ? W.update.next(nextWords(store.state.memory, now.value).long) : null))

onMounted(() => document.getElementById('update-cancel')?.focus({ preventScroll: true }))
</script>

<template>
  <section
    id="update-question"
    class="mx-auto flex w-full max-w-column flex-col gap-4 rounded-composer border border-border bg-popover p-4 text-popover-foreground shadow-composer"
    role="dialog"
    aria-labelledby="update-question-title"
    aria-describedby="update-question-says"
    @keydown.esc.prevent="emit('cancel')"
  >
    <div class="flex items-start gap-3">
      <AppSeal tile />
      <div class="min-w-0">
        <h2 id="update-question-title" class="font-heading text-lg font-semibold">{{ W.update.heading }}</h2>
        <p id="update-question-says" class="mt-0.5 text-sm text-muted-foreground wrap-anywhere">
          {{ says[0] }}<bdi v-if="props.agent">{{ props.agent }}</bdi>{{ says[1] }}
          <span v-if="next" data-testid="update-next">{{ next }}</span>
        </p>
      </div>
    </div>
    <div class="grid grid-cols-2 gap-2 md:flex md:justify-end">
      <Button id="update-cancel" variant="outline" class="md:min-w-30" @click="emit('cancel')">{{ W.update.cancel }}</Button>
      <Button id="update-go" variant="default" class="md:min-w-30" @click="emit('go')">{{ W.update.go }}</Button>
    </div>
  </section>
</template>
