<script setup lang="ts">
// DashboardView: the dashboard, a view of the frame of its own: its page
// (DashboardPage), whose tiles pass beneath the frame's top, and the row that
// the top holds for it (DashboardTop), which this view puts in the place that
// the frame gives it there, `top`, so that the frame knows nothing of what
// stands in it; and, over both, the panel that is open (PanelDialog).
//
// It takes the App's one dashboard (src/dashboard.ts), and opens it for as long
// as it is on the screen, which has it read afresh; asks for all of it again
// where the page's Retry does; and has it read once more as a share's window
// starts again, or as a day that is shown has ended, neither of which any notice
// tells (lib/dashboard.ts, lapsed()). While it is not on the screen it asks for
// nothing.
//
// It offers arranging, and holds whether that is going on, and nothing more of
// it: which tile is picked is the page's, and the order, the sizes and what is
// shown are the one dashboard's, which is asked for each change as it is made
// and gives it back at once. It begins by Edit in the top, which is there once
// there is a dashboard, or as a finger lifts a tile, and ends by Done or by
// Escape, which leaves the view only once it is over. A tile in the hand takes
// Escape first (lib/drag.ts), and then the bar (DashboardArrange.vue). Left while
// it is arranged, the view opens again to be read, with nothing lost by it.
//
// A press on a question, on its tile or in its panel, quotes it in the message
// being written (lib/quoted.ts), as its panel shows it, and says so by `reply`,
// with which it is: where the answer is written is the frame's to know, and the
// view closes with a panel that is open. The page and the panel mark those that
// stand in the message, but for one that has changed since it was quoted: that
// is another question, and a press on it puts it in the old one's place. A
// press on one that is marked quotes nothing, and is said all the same.
//
// The view is what scrolls, and reaches from the screen's upper edge, beneath
// the top, to its lower one, where the page keeps clear of a phone's home
// indicator by itself. The light it stands in is its own ground, lit at the
// screen's edge and gone into the page's ground some way down, which stays
// where it is as the page scrolls.
//
// A press on a tile opens its panel, which is known by its ID and drawn as the
// dashboard holds it, so that what is read while it is open is there at once.
// Where it goes meanwhile, from the dashboard or from what is shown, it stays
// open as it was last shown, says that it has gone and cannot be asked for
// again, until the user closes it, or it is back. It is taken off the page once
// it has said that it is closed, since a dialog taken off while it is open gives
// the focus to nothing; and the focus is then given to the tile it was opened
// from, since where a tap focuses nothing the browser has nothing to give it
// back to, or, where that has gone, to the title. A question in it that has the
// focus as it is answered, by another device or by the message on its way, loses
// it with its control, and the panel's title is given it.
//
// A press on a file in an opened panel is said by `view` for a picture, which
// opens over the panel, and by `read` for Markdown or text, with where it stood
// (lib/panel-standing.ts): the view closes as that is read. backToPanel() is the
// way back to there: the page and the panel are scrolled as they were, with the
// focus on the file's row, given it last, since the view and the panel each give
// it to their own title as they come. What has changed meanwhile is told by where
// the focus goes: on the panel's title where the row is gone or opens no more;
// and on the page's where the panel is shown no more, which the page then says
// by its title, as of any panel that has gone (lib/dashboard.ts, tellGone()).
// backToRow() is the way back from the viewer, over the panel that is still open:
// the focus goes as it does there, to the picture's row or to the panel's title.
//
// It opens with the focus on its title. The way back is said by `back`, and is
// the frame's to go.
import { useEventListener } from '@vueuse/core'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, useTemplateRef, watch } from 'vue'
import { store } from '../app'
import { dashboard } from '../dashboard'
import { useNow } from '../lib/clock'
import { goneFrom, hasGone, isShown, type HeldPanel } from '../lib/dashboard'
import type { AttachedFile } from '../lib/files'
import { useKeptFocus } from '../lib/kept-focus'
import type { PanelStanding } from '../lib/panel-standing'
import { heldAsQuoted, quotedOf, type QuotedId } from '../lib/quoted'
import { W } from '../lib/words'
import DashboardPage from './DashboardPage.vue'
import DashboardTop from './DashboardTop.vue'
import PanelDialog from './PanelDialog.vue'

defineOptions({ inheritAttrs: false })

defineProps<{ agent: string; top: string }>()
const emit = defineEmits<{ back: []; reply: [question: QuotedId]; view: [file: AttachedFile]; read: [file: AttachedFile, stood: PanelStanding] }>()

const { state } = dashboard
onBeforeUnmount(dashboard.open())

const now = useNow()
watch(() => dashboard.lapsed(now.value), (hasLapsed) => hasLapsed && dashboard.refresh())

// How far the page is scrolled before the title in the top gives way to it.
const STILL = 8
const isPassing = ref(false)

// Whether the page is being arranged. The frame's own Escape is heard on the
// document (App.vue): this one is heard before it, on the body, where a key goes
// while nothing has the focus too. One that is taken already is passed over, and
// so is one in a dialog over the view, which is that one's.
const isArranging = ref(false)
useEventListener(document.body, 'keydown', (event: KeyboardEvent) => {
  if (event.key !== 'Escape' || !isArranging.value || event.defaultPrevented) return
  if (event.target instanceof Element && event.target.closest('dialog')) return
  event.preventDefault()
  isArranging.value = false
})

// The panel that is open, by its ID; and that panel as it is now.
const openedId = ref<string | null>(null)
const opened = computed<HeldPanel | null>((before) => {
  if (openedId.value === null) return null
  const now = state.panels.find(({ id, shown }) => shown && id === openedId.value)
  return now ?? (before ? goneFrom(before) : null)
})

// What stands in the message, of all the panels and of the one that is open.
const { quoted } = store
const marked = computed(() => state.panels.flatMap((panel) => heldAsQuoted(quoted.state.things, panel)))
const markedInOpened = computed(() => (opened.value ? heldAsQuoted(quoted.state.things, opened.value).map(({ number }) => number) : []))
function reply(panel: HeldPanel, number: number) {
  const question = quotedOf(panel, number)
  if (!question) return
  quoted.quote(question)
  emit('reply', question)
}

const scroller = useTemplateRef<HTMLElement>('scroller')
const row = useTemplateRef<InstanceType<typeof DashboardTop>>('row')
const title = () => (row.value?.$el as HTMLElement | undefined)?.querySelector('h1')
const tileOf = (id: string) => [...(scroller.value?.querySelectorAll<HTMLElement>('[data-panel]') ?? [])].find((tile) => tile.dataset.panel === id)?.querySelector('button')
const giveFocus = (to: () => HTMLElement | null | undefined) => void nextTick(() => to()?.focus({ preventScroll: true }))
onMounted(() => giveFocus(title))
function closed() {
  const id = openedId.value!
  openedId.value = null
  giveFocus(() => tileOf(id) ?? title())
}
const dialog = useTemplateRef<InstanceType<typeof PanelDialog>>('dialog')
const dialogElement = computed(() => (dialog.value?.$el ?? null) as HTMLElement | null)
useKeptFocus(dialogElement, () => () => dialogElement.value?.querySelector('h2'))

const standing = (file: AttachedFile, scrolled: number): PanelStanding => ({ panel: opened.value!.id, file: file.id, page: scroller.value!.scrollTop, scrolled })
async function backToPanel(stood: PanelStanding) {
  scroller.value!.scrollTop = stood.page
  if (!isShown(stood.panel, state.panels)) return dashboard.tellGone(stood.panel)
  openedId.value = stood.panel
  await nextTick()
  dialog.value?.backToRow(stood)
}
const backToRow = ({ id }: AttachedFile) => dialog.value?.toRow(id)
defineExpose({ backToPanel, backToRow })
</script>

<template>
  <main
    ref="scroller"
    v-bind="$attrs"
    data-testid="dashboard-view"
    class="min-h-0 flex-1 overflow-x-hidden overflow-y-auto overscroll-contain bg-linear-to-b from-lit to-transparent bg-size-[100%_24rem] bg-no-repeat"
    :aria-label="W.dashboard.title"
    @scroll.passive="isPassing = ($event.target as HTMLElement).scrollTop > STILL"
  >
    <DashboardPage
      :phase="state.phase"
      :failure="state.failure"
      :panels="state.panels"
      :refreshing="state.refreshing"
      :not-kept="state.notKept"
      :now="now"
      :agent="agent"
      takes-replies
      :quoted="marked"
      arranges
      :arranging="isArranging"
      @open="(id) => (openedId = id)"
      @reply="({ panel, number }) => reply(state.panels.find(({ id }) => id === panel)!, number)"
      @retry="dashboard.retry()"
      @edit="isArranging = true"
      @arrange="(order, id) => dashboard.arrange(order, id)"
      @size="(id, size) => dashboard.resize(id, size)"
      @choose="(id, shown) => dashboard.choose(id, shown)"
      @again="dashboard.again()"
      @noted="dashboard.noted()"
    />
  </main>
  <!-- Once the frame has the place for it. -->
  <Teleport defer :to="top"><DashboardTop ref="row" :arranges="state.phase === 'shown'" :arranging="isArranging" :saving="state.saving" :passing="isPassing" @back="emit('back')" @edit="isArranging = true" @done="isArranging = false" /></Teleport>
  <PanelDialog
    v-if="opened"
    ref="dialog"
    :panel="opened"
    :now="now"
    :agent="agent"
    takes-replies
    :quoted="markedInOpened"
    :retries="!hasGone(opened)"
    @reply="(number) => reply(opened!, number)"
    @view="(file) => emit('view', file)"
    @read="(file, scrolled) => emit('read', file, standing(file, scrolled))"
    @retry="dashboard.refresh(opened.id)"
    @close="closed"
  />
</template>
