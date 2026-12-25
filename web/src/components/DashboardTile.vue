<script setup lang="ts">
// DashboardTile: one panel's tile as it stands on the dashboard's page, to be
// read and, by `arranging`, to be arranged. Read, a press on it or on a question
// in it is said with the panel's ID, by `open` and by `reply`. Arranged, nothing
// that the tile holds answers, and one control over the whole of it picks it,
// which `pick` says, and whether by a key; the tile is then drawn a little
// smaller, and the one picked whole, with a line round it.
//
// `held` is while it is in the user's hand, and nothing of it answers then.
// What the finger came down on is made inert for it, and for arranging, and
// never leaves the page or is drawn as something else, since the touch would
// be lost with it (ui/wall).
//
// It is a part of its own so that what it is given is the same while another
// tile is carried past it, and it is not drawn again.
import type { HeldPanel } from '../lib/dashboard'
import PanelTile from './PanelTile.vue'

defineProps<{ panel: HeldPanel; now: Date; agent: string; takesReplies: boolean; quoted?: readonly number[]; told: boolean; across: number; held: boolean; arranging: boolean; picked: boolean }>()
const emit = defineEmits<{ open: [id: string]; reply: [question: { panel: string; number: number }]; pick: [id: string, byKey: boolean] }>()
</script>

<template>
  <div data-testid="dashboard-tile" :data-panel="panel.id" class="relative grid min-w-0 scroll-mt-1.75 scroll-mb-[var(--foot-height)]" :inert="held">
    <button
      v-if="arranging"
      type="button"
      data-testid="tile-pick"
      class="absolute inset-0 z-2 scroll-mt-1.75 scroll-mb-[var(--foot-height)] rounded-panel focus-visible:outline-offset-3"
      :aria-label="panel.title"
      :aria-pressed="picked"
      @click="(event) => emit('pick', panel.id, event.detail === 0)"
    />
    <div :class="['grid min-w-0 transition-[scale] duration-base ease-standard motion-reduce:transition-none', arranging && (picked ? 'z-1 rounded-panel shadow-lg outline-3 outline-primary-text' : 'scale-[.965]')]">
      <PanelTile
        :panel="panel"
        :now="now"
        :agent="agent"
        :takes-replies="takesReplies"
        :quoted="quoted"
        :told="told"
        :across="across"
        :inert="arranging"
        @press="emit('open', panel.id)"
        @reply="(number) => emit('reply', { panel: panel.id, number })"
      />
    </div>
  </div>
</template>
