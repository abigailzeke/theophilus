<script setup lang="ts">
// BoxAlert: what went wrong with something in the message box, as the kit's red
// band, where that thing stands: a sentence, or a list of them, each once. The
// band is its own ground, so that its words are read whatever passes beneath the
// glass, and its corner runs with the box's, 8 inside it.
import { CircleAlertIcon } from '@lucide/vue'
import { computed } from 'vue'
import { Alert, AlertDescription } from '@/components/ui/alert'

const props = defineProps<{ sentences: readonly string[] }>()
const said = computed(() => [...new Set(props.sentences)])
</script>

<template>
  <Alert variant="destructive" role="alert" class="rounded-[calc(var(--radius-composer)-var(--spacing)*2)]">
    <CircleAlertIcon aria-hidden="true" />
    <AlertDescription>
      <template v-if="said.length === 1">{{ said[0] }}</template>
      <ul v-else class="flex flex-col gap-1">
        <li v-for="sentence in said" :key="sentence">{{ sentence }}</li>
      </ul>
    </AlertDescription>
  </Alert>
</template>
