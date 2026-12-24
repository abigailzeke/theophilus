<script setup lang="ts">
// The capsule of a panel of the dashboard, a part of the App's own, in each
// kind of thing that leads one, then as it is read, as it could not be, and
// with nothing to say; and open, each in an element named
// kit-capsule-<state>. The last stands over a stand-in for the conversation
// and the one blur of the layer that will hold the capsules. Its panels are
// made up, in kit/panels.ts. e2e/kit/panel-capsule.mjs drives it.
import { ref } from 'vue'
import PanelCapsule from '@/components/PanelCapsule.vue'
import { AGENT, KINDS, LONGS, NOW, STATES, shareAlone } from '../panels'

const { long, longWho, longStatus, longPair, longName } = LONGS
const CLOSED = { ...KINDS, ...STATES, long, longWho, longStatus, longPair, longName }
const kebab = (name: string) => name.replace(/[A-Z]/g, (letter) => `-${letter.toLowerCase()}`)
const OPEN = { ...KINDS, ...STATES, long }
const SIX = [KINDS.time, KINDS.who, KINDS.picture, KINDS.status, shareAlone, KINDS.share]
const open = ref(-1)
</script>

<template>
  <div class="mx-auto flex max-w-column flex-col gap-3 px-3 py-8">
    <h2 class="text-xl font-semibold">panel, capsule</h2>
    <div class="flex flex-wrap gap-2">
      <div v-for="(panel, name) in CLOSED" :key="name" :data-testid="`kit-capsule-${kebab(name)}`" class="max-w-full p-1"><PanelCapsule :panel="panel" :now="NOW" :agent="AGENT" /></div>
    </div>
    <div data-testid="kit-capsule-roomy" class="p-1"><PanelCapsule :panel="KINDS.status" :now="NOW" :agent="AGENT" /></div>
    <div v-for="(panel, name) in OPEN" :key="name" :data-testid="`kit-capsule-open-${kebab(name)}`" class="p-1"><PanelCapsule :panel="panel" :now="NOW" :agent="AGENT" open /></div>
    <div data-testid="kit-capsule-six" class="relative isolate overflow-hidden px-3 py-10">
      <div class="absolute inset-0 -z-1 flex flex-col gap-6 py-4" aria-hidden="true">
        <span class="ml-auto h-20 w-3/4 rounded-tile bg-user-tile" /><span class="h-16 w-2/3 rounded-tile bg-agent-tile" /><span class="ml-auto h-20 w-3/4 rounded-tile bg-user-tile" />
        <span class="absolute inset-0 bg-background/55 backdrop-blur-md" />
      </div>
      <ul role="list" class="flex flex-wrap gap-2">
        <li v-for="(panel, index) in SIX" :key="index" :class="['max-w-full min-w-0', open === index && 'w-full']"><PanelCapsule :panel="panel" :now="NOW" :agent="AGENT" :open="open === index" @toggle="open = open === index ? -1 : index" /></li>
      </ul>
    </div>
  </div>
</template>
