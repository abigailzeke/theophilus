<script setup lang="ts">
// UpdateQuestion: the confirmation "Update now" asks first, shown in the
// footer in place of MessageComposer, as a raised card of the box's shape
// with the App's seal beside its words. It holds a heading, what updating
// does (with the agent's name), and two buttons: Cancel, first and
// focused, then "Update now". Escape acts as Cancel and changes nothing.
import { computed, onMounted } from 'vue'
import { Button } from '@/components/ui/button'
import { W } from '../lib/words'
import AppSeal from './AppSeal.vue'

const props = defineProps<{ agent: string }>()
const emit = defineEmits<{ cancel: []; go: [] }>()

const says = computed(() => W.update.says(props.agent))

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
      <span class="grid size-10 shrink-0 place-items-center rounded-md border border-app-edge"><AppSeal /></span>
      <div class="min-w-0">
        <h2 id="update-question-title" class="font-heading text-lg font-semibold">{{ W.update.heading }}</h2>
        <p id="update-question-says" class="mt-0.5 text-sm text-muted-foreground wrap-anywhere">
          {{ says[0] }}<bdi v-if="props.agent">{{ props.agent }}</bdi>{{ says[1] }}
        </p>
      </div>
    </div>
    <div class="grid grid-cols-2 gap-2 md:flex md:justify-end">
      <Button id="update-cancel" variant="outline" class="md:min-w-30" @click="emit('cancel')">{{ W.update.cancel }}</Button>
      <Button id="update-go" variant="default" class="md:min-w-30" @click="emit('go')">{{ W.update.go }}</Button>
    </div>
  </section>
</template>
