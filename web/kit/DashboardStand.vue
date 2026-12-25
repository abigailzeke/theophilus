<script setup lang="ts">
// A dashboard as the App will hold one, for the kit's page of it: the page
// (DashboardPage.vue) in a view that scrolls beneath its top, which has the
// height of the window, as a view of the App's frame has (App.vue), and takes
// what is asked of it at once, or, by `takes` false, nothing. Or, by `served`,
// its panels are held as the App will hold them, by the App's own store over a
// server that is made up (kit/made-up-server.ts). What the page and its top
// said, in order, stands on it as `data-said`. A drive gives it something else
// by the event kit-give, whose detail is a function of what it holds, and of
// that server where it has one.
import { useResizeObserver } from '@vueuse/core'
import { computed, reactive, ref, shallowRef, useTemplateRef, watch } from 'vue'
import DashboardPage, { type PanelQuestion } from '@/components/DashboardPage.vue'
import DashboardTop from '@/components/DashboardTop.vue'
import { ScrollEdge } from '@/components/ui/scroll-edge'
import type { DashboardPhase, HeldPanel } from '@/lib/dashboard'
import { W, sentenceFor } from '@/lib/words'
import { madeUpServer, type MadeUpServer } from './made-up-server'
import { AGENT, NOW } from './panels'

export interface Stood {
  phase: DashboardPhase
  failure: string | null
  panels: HeldPanel[]
  arranges: boolean
  arranging: boolean
  refreshing: boolean
  refused: string | null
  takes: boolean
  served: boolean
}
const props = defineProps<{ given: Partial<Stood> }>()
const stood = reactive<Stood & { quoted: PanelQuestion[] }>({ phase: 'shown', failure: null, panels: [], arranges: true, arranging: false, refreshing: false, refused: null, takes: true, served: false, quoted: [], ...props.given })
const said = ref<string[]>([])
const say = (...words: unknown[]) => void said.value.push(words.join(' '))
const panelOf = (id: string) => stood.panels.find((panel) => panel.id === id)!

const D = W.dashboard
const server = shallowRef<MadeUpServer | null>(null)
watch(() => stood.served, (isServed) => (server.value = isServed ? madeUpServer(stood.panels) : null), { flush: 'sync', immediate: true })
// What the page is given: what stands here, or what the store holds, with why
// the last change was not kept, in words.
const held = computed(() => {
  if (!server.value) return stood
  const { phase, failure, panels, notArranged } = server.value.dashboard.state
  const notSaved = panels.find((panel) => panel.notSaved !== null)?.notSaved ?? null
  const refused = notArranged !== null ? sentenceFor(notArranged, D.notArrangedFor, D.notSaved) : notSaved !== null ? sentenceFor(notSaved, D.notSavedFor, D.notSaved) : null
  return { ...stood, phase, failure, panels, refused }
})

function arrange(order: readonly string[]) {
  say('arrange', order)
  if (server.value) void server.value.dashboard.arrange(order)
  else if (stood.takes) stood.panels = order.map(panelOf)
}
function choose(id: string, shown: boolean) {
  say('choose', id, shown)
  if (server.value) void server.value.dashboard.choose(id, shown)
  else change(id, { shown })
}
function change(id: string, more: Partial<HeldPanel>) {
  if (stood.takes) stood.panels = stood.panels.map((panel) => (panel.id === id ? { ...panel, ...more } : panel))
}
function reply({ panel, number }: PanelQuestion) {
  say('reply', panel, number)
  if (!stood.quoted.some((one) => one.panel === panel && one.number === number)) stood.quoted = [...stood.quoted, { panel, number }]
}

const stand = useTemplateRef<HTMLElement>('stand')
useResizeObserver(useTemplateRef<HTMLElement>('header'), ([entry]) => stand.value?.style.setProperty('--top-height', `${entry.borderBoxSize[0].blockSize}px`), { box: 'border-box' })
const isPassing = ref(false)
// As the window was first, since a picture taken of the page makes it another
// height for a moment.
const HEIGHT = window.innerHeight
</script>

<template>
  <section ref="stand" :style="{ height: `${HEIGHT}px` }" :data-said="said.join(' | ')" class="relative isolate flex flex-col overflow-clip bg-background" @kit-give="($event as CustomEvent<(given: Stood, server: MadeUpServer | null) => void>).detail(stood, server)">
    <div class="absolute inset-x-0 top-0 -z-1 h-96 bg-linear-to-b from-lit to-transparent" />
    <header ref="header" class="relative z-top flex-none">
      <ScrollEdge class="[--color-background:var(--color-lit)]" />
      <div class="px-4 pt-[calc(env(safe-area-inset-top)+--spacing(2))] pb-top-foot max-[22rem]:px-2.5 md:px-6">
        <DashboardTop :arranges="stood.arranges && stood.phase === 'shown'" :arranging="stood.arranging" :saving="server?.dashboard.state.savingOrder" :passing="isPassing" @back="say('back')" @edit="(say('edit'), (stood.arranging = true))" @done="(say('done'), (stood.arranging = false))" />
      </div>
    </header>
    <main data-testid="view" class="relative -mt-[var(--top-height,0px)] min-h-0 flex-1 scroll-pt-[var(--top-height,0px)] overflow-x-hidden overflow-y-auto overscroll-contain pt-[var(--top-height,0px)]" @scroll.passive="isPassing = ($event.target as HTMLElement).scrollTop > 8">
      <DashboardPage
        v-bind="held"
        :now="NOW"
        :agent="AGENT"
        takes-replies
        @open="(id) => say('open', id)"
        @reply="reply"
        @retry="say('retry')"
        @edit="(say('edit'), (stood.arranging = true))"
        @arrange="arrange"
        @size="(id, size) => (say('size', id, size), change(id, { size }))"
        @choose="choose"
        @again="say('again')"
      />
    </main>
  </section>
</template>
