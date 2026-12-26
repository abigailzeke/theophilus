<script setup lang="ts">
// DashboardView: the dashboard, a view of the frame of its own: its page
// (DashboardPage), whose tiles pass beneath the frame's top, and the row that
// the top holds for it (DashboardTop), which this view puts in the place that
// the frame gives it there, `top`, so that the frame knows nothing of what
// stands in it.
//
// It takes the App's one dashboard (src/dashboard.ts), and opens it for as long
// as it is on the screen, which has it read afresh; asks for all of it again
// where the page's Retry does; and has it read once more as a share's window
// starts again, which no notice tells. While it is not on the screen it asks
// for nothing. It offers neither arranging nor a reply to a question yet, so
// that nothing on the page does nothing.
//
// The view is what scrolls, and reaches from the screen's upper edge, beneath
// the top, to its lower one, where the page keeps clear of a phone's home
// indicator by itself. The light it stands in is its own ground, lit at the
// screen's edge and gone into the page's ground some way down, which stays
// where it is as the page scrolls.
//
// It opens with the focus on its title. The way back is said by `back`, and is
// the frame's to go.
import { nextTick, onBeforeUnmount, onMounted, ref, useTemplateRef, watch } from 'vue'
import { dashboard } from '../dashboard'
import { useNow } from '../lib/clock'
import { W } from '../lib/words'
import DashboardPage from './DashboardPage.vue'
import DashboardTop from './DashboardTop.vue'

defineProps<{ agent: string; top: string }>()
const emit = defineEmits<{ back: [] }>()

const { state } = dashboard
onBeforeUnmount(dashboard.open())

const now = useNow()
watch(() => dashboard.lapsed(now.value), (hasLapsed) => hasLapsed && dashboard.refresh())

// How far the page is scrolled before the title in the top gives way to it.
const STILL = 8
const isPassing = ref(false)

const row = useTemplateRef<InstanceType<typeof DashboardTop>>('row')
const toTitle = () => void nextTick(() => (row.value?.$el as HTMLElement | undefined)?.querySelector('h1')?.focus({ preventScroll: true }))
onMounted(toTitle)
</script>

<template>
  <main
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
      @retry="dashboard.retry()"
      @again="dashboard.again()"
      @noted="dashboard.noted()"
    />
    <!-- Once the frame has the place for it. -->
    <Teleport defer :to="top"><DashboardTop ref="row" :passing="isPassing" @back="emit('back')" /></Teleport>
  </main>
</template>
