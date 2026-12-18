<script setup lang="ts" generic="Key extends string">
// SettingsIndex: the index of Settings' sections, beside them on a wide
// screen. Each section is a ghost Button that moves to it, its id
// `settings-index-<key>`, and the one the user is at is marked current, by
// aria-current and in the pale green. Where it stands, and whether it is
// shown, is its caller's.
import { Button } from '@/components/ui/button'

const props = defineProps<{
  // The index's name.
  label: string
  sections: ReadonlyArray<{ key: Key; label: string }>
  current: Key
}>()
const emit = defineEmits<{ move: [key: Key] }>()
</script>

<template>
  <nav data-testid="settings-index" :aria-label="props.label">
    <ul class="flex flex-col gap-1">
      <li v-for="section in props.sections" :key="section.key">
        <Button
          :id="`settings-index-${section.key}`"
          variant="ghost"
          type="button"
          class="w-full justify-start px-4 text-base"
          :class="props.current === section.key && 'bg-primary-subtle font-semibold text-primary-text'"
          :aria-current="props.current === section.key ? 'location' : undefined"
          @click="emit('move', section.key)"
        >
          {{ section.label }}
        </Button>
      </li>
    </ul>
  </nav>
</template>
