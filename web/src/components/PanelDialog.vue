<script setup lang="ts">
// PanelDialog: a panel opened, by the kit's dialog. On a phone it stands on
// the window's foot, as tall as what it holds, and at its tallest leaves the
// page in sight above it; from a tablet's width it stands in the middle. It
// says of itself what its tile said, whole, all of it from the panel's glance
// (lib/glance.ts): why it could not be read again and how old it is, at its
// head; what leads it, large, where that is a state or a line alone; and its
// blocks, each whole. A tool's state is of now and the blocks under it are
// not, so there how old they are stands over them.
//
// All of that passes as it is scrolled, the title too, so that however long
// it is every block can be brought into the open. Two rows stay where they
// are, over what passes: the one at the head, which has the control that asks
// for the panel again, where it could not be read, and is there without it
// too, so that nothing is cut by the panel's bare edge there; and that of what
// closes it, one control in one place, at the foot on a phone, at the thumb,
// however tall the panel is, and at the head from a tablet's width. What
// passes under either row gives way into the dialog's own ground by a plain
// fade, which begins 2 steps before the row, and at the head only once
// something has passed: Chrome draws no mask on a blur inside a box that is
// both rounded and clipped.
//
// Each row is a part of what scrolls, held at its edge, so that it takes a
// press that misses its control, which would else be on what has passed out
// of sight there, and a drag begun on it still scrolls the panel. The one at
// the foot has its own room under the last block, so that at the end of a
// long panel nothing is left beneath it. What a key gives the focus to is
// scrolled clear of both rows; and the two controls on them, which nothing
// covers, have scroll margins that say so, or a key that came to either would
// scroll the panel for it.
//
// Read for the first time, it has the shapes of what it will hold in place of
// its blocks. Once the control at its head has gone, as the answer that fills
// the panel takes it away, a focus that was on it is on the title.
//
// It is open for as long as it is on the page, and says by `close` that it
// has closed, by `retry` that it is to be read again, and by `reply` which of
// its questions was pressed, one event whether that is only asked or is
// quoted already. It does none of these itself.
import { RotateCwIcon } from '@lucide/vue'
import { computed, ref, useTemplateRef, watch } from 'vue'
import { Button } from '@/components/ui/button'
import { Dialog, DialogBody, DialogClose, DialogTitle } from '@/components/ui/dialog'
import { Glass } from '@/components/ui/glass'
import { Spinner } from '@/components/ui/spinner'
import { drawnBlocks, onlyLine, stateFirst, type HeldPanel } from '../lib/dashboard'
import { asOfWords, secondLine } from '../lib/glance'
import { usePanelGlance } from '../lib/panel-glance'
import { W, isolated } from '../lib/words'
import DashboardBlock from './DashboardBlock.vue'
import PanelSays from './PanelSays.vue'
import PanelShapes from './PanelShapes.vue'

const props = withDefaults(defineProps<{ panel: HeldPanel; now: Date; agent?: string; takesReplies?: boolean; quoted?: readonly number[] }>(), { agent: '', quoted: () => [] })
const emit = defineEmits<{ close: []; retry: []; reply: [number: number] }>()
const D = W.dashboard

const { glance, isFirstRead, status } = usePanelGlance(props)
// Whether what leads is the state of the panel's tool; and the panel's one
// line, where that is all it holds.
const isOfATool = computed(() => stateFirst(props.panel) !== null)
const line = computed(() => onlyLine(props.panel))

// What is said large, and the line under it: where a tool comes from, and
// the panel's one line; or what is said of a time, and the time.
const says = computed(() => {
  const { lead, kind } = glance.value
  if (lead.kind !== 'status') return line.value === null ? null : { text: line.value, line: '' }
  if (isOfATool.value) return { text: lead.text, line: [kind && D.kindOf[kind], line.value && isolated(line.value)].filter(Boolean).join(D.between) }
  return { text: lead.text, line: secondLine(lead) }
})
const blocks = computed(() => (line.value === null ? drawnBlocks(props.panel).slice(says.value ? 1 : 0) : []))
const age = computed(() => glance.value.asOf && asOfWords(glance.value.asOf, props.now))
// Whether `status` says why, which is then at the head for the eye alone, so
// that it is heard once.
const isWhySaid = computed(() => glance.value.failure !== null && status.value === glance.value.failure)

// How far it is scrolled, in points, before anything of it has passed.
const STILL = 8
const isPassing = ref(false)
const passed = ({ currentTarget }: Event) => (isPassing.value = (currentTarget as HTMLElement).scrollTop > STILL)

// Before the control goes, so that the focus is never on nothing.
const title = useTemplateRef<InstanceType<typeof DialogTitle>>('title')
const control = useTemplateRef<InstanceType<typeof Button>>('control')
watch(() => glance.value.failure === null, (isGoing) => {
  if (isGoing && control.value && document.activeElement === control.value.$el) (title.value!.$el as HTMLElement).focus({ preventScroll: true })
})

// What lies over what passes, whole to its last 4 steps and gone at its end,
// 2 of them past its row: what is still seen there is pressed as it is seen.
const FADE = 'pointer-events-none absolute inset-x-0 -z-1 from-popover from-[calc(100%-var(--spacing)*4)] to-transparent'
</script>

<template>
  <Dialog
    open
    scrim-closes
    data-testid="panel-dialog"
    class="rounded-panel max-md:right-[max(--spacing(2),env(safe-area-inset-right))] max-md:bottom-0 max-md:left-[max(--spacing(2),env(safe-area-inset-left))] max-md:mb-2 max-md:max-h-[calc(100dvh-env(safe-area-inset-top)-var(--spacing)*4)] dark:[--color-border-subtle:var(--color-border)] [--beside:calc(var(--spacing-target)+--spacing(6))] [--head:calc(var(--spacing-target)+--spacing(5.5))] [--under:max(--spacing(3.5),env(safe-area-inset-bottom)-var(--spacing)*2)]"
    @update:open="emit('close')"
  >
    <DialogBody data-testid="panel-body" class="flex flex-col scroll-pt-(--above) scroll-pb-(--below) px-0 pb-0 [--above:calc(var(--head)+var(--spacing)*2)] [--below:calc(var(--spacing-target)+var(--under)+var(--spacing)*4)] md:px-2 md:pb-4 md:[--below:--spacing(4)]" @scroll.passive="passed">
      <div data-testid="panel-head" :class="['px-4 pt-5 pb-3.5', glance.failure === null ? 'md:pr-(--beside)' : 'pr-(--beside) md:pr-[calc(var(--beside)*2)]']">
        <DialogTitle ref="title"><bdi>{{ panel.title }}</bdi></DialogTitle>
        <p data-testid="panel-status" class="sr-only" role="status">{{ status }}</p>
        <p v-if="glance.failure" data-testid="panel-why" class="text-sm text-destructive wrap-anywhere"><span :aria-hidden="isWhySaid || undefined">{{ glance.failure }}</span> <span v-if="age && !isOfATool" class="text-muted-foreground">{{ age }}</span></p>
        <p v-else-if="age && !isOfATool" data-testid="panel-age" class="text-sm text-muted-foreground">{{ age }}</p>
      </div>
      <!-- Heard after why it is there, and drawn at the head, taking no room
           there. From a tablet's width what closes the panel stands on it. -->
      <div :class="['sticky top-0 z-top order-first -mb-(--head) flex h-(--head) flex-none justify-end px-4 pt-3.5 md:pr-(--beside)', !isPassing && 'pointer-events-none']">
        <div data-testid="panel-head-fade" aria-hidden="true" :class="[FADE, 'top-0 -bottom-2 bg-linear-to-b transition-opacity duration-fast motion-reduce:transition-none', !isPassing && 'opacity-0']" />
        <Button v-if="glance.failure" ref="control" data-testid="panel-refresh" class="pointer-events-auto scroll-mt-[calc(var(--above)*-1)] scroll-mb-(--above)" variant="outline" size="round" type="button" :aria-label="D.refresh(panel.title)" :aria-disabled="panel.refreshing ? 'true' : undefined" @click="emit('retry')"><Spinner v-if="panel.refreshing" /><RotateCwIcon v-else aria-hidden="true" /></Button>
      </div>

      <PanelShapes v-if="isFirstRead" :awaits="panel.awaits" :rows="panel.rows ?? undefined" />
      <template v-else>
        <PanelSays v-if="says" :mark="glance.mark" :kind="glance.kind" :ground="glance.ground" :text="says.text" :line="says.line" :old="glance.old" />
        <div v-if="blocks.length" :class="says && 'border-t border-border-subtle'">
          <p v-if="age && isOfATool" data-testid="panel-age" class="px-4 pt-3 text-sm text-muted-foreground">{{ age }}</p>
          <div class="divide-y divide-border-subtle"><DashboardBlock v-for="(block, index) in blocks" :key="index" :block="block" :now="now" :agent="agent" :takes-replies="takesReplies" :quoted="quoted" :old="panel.failure !== null" @reply="(number) => emit('reply', number)" /></div>
        </div>
        <p v-else-if="glance.lead.kind === 'nothing' && glance.failure === null" data-testid="panel-nothing" class="px-4 pt-1 text-sm text-muted-foreground">{{ D.nothing }}</p>
      </template>

      <!-- What closes it, last in the order of the focus at every width. From
           a tablet's width its row is as wide as itself, over the head's. -->
      <div class="sticky bottom-0 z-top flex flex-none justify-end px-3.5 pt-2 pb-(--under) md:top-3.5 md:bottom-auto md:order-first md:-mb-(--spacing-target) md:self-end md:px-1.5 md:py-0">
        <div data-testid="panel-foot-fade" aria-hidden="true" :class="[FADE, '-top-2 bottom-0 bg-linear-to-t md:hidden']" />
        <Glass><DialogClose data-testid="panel-close" class="max-md:scroll-mt-(--below) max-md:scroll-mb-[calc(var(--below)*-1)] md:scroll-mt-[calc(var(--above)*-1)] md:scroll-mb-(--above)" :label="D.close" /></Glass>
      </div>
    </DialogBody>
  </Dialog>
</template>
