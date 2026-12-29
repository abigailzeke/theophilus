<script setup lang="ts">
// PanelDialog: a panel opened, by the kit's dialog. On a phone it stands on
// the window's foot, as tall as what it holds, and at its tallest leaves the
// page in sight above it; from a tablet's width it stands in the middle. It
// says of itself what its tile said, whole, all of it from the panel's glance
// (lib/glance.ts): why it could not be read again and how old it is, at its
// head; what leads it, large, where that is a state or a line alone; and its
// blocks, each whole. A tool's state is of now and the blocks under it are
// not, so there how old they are stands over them. One that says of itself what
// it is while it holds nothing says that as large, under its icon, with what the
// user can do then.
//
// What to do about it stands under why it could not be read: at once, where
// asking again gets the same, or where there is nothing else to show; and else
// once that has been asked for here and failed, from then on for as long as it is
// so for the same reason.
//
// All of that passes as it is scrolled, the title too, so that however long
// it is every block can be brought into the open. Two rows stay where they
// are, one at either edge, over what passes, which gives way under each into
// the dialog's own ground by a plain fade, so that no edge of the panel cuts
// it: Chrome draws no mask on a blur inside a box that is both rounded and
// clipped. On the one at the head is the control that asks for the panel
// again, where it could not be read; or none, with no room kept for it, where
// there is nothing to ask for, as of a panel that has gone (`retries`). What
// closes it is one control in one
// place: on the one at the foot on a phone, at the thumb, however tall the
// panel is, and on the one at the head from a tablet's width.
//
// Each row is a part of what scrolls, held at its edge. Where it wholly covers
// what has passed under it, it takes every press but its control's, for nobody,
// so that one which misses that control answers no question that is not seen
// there. Where its fade lets anything be seen it takes none: whether that is
// pressed is for what lies under it to say. For that the panel tells its blocks
// what of it is in the open, by the kit's OPEN_PART: what stands between the two
// rows, or up to the panel's own edge where nothing has passed under a row and
// its fade is not there. A row ends half way down its fade, so that what stands
// past it is hidden by less than half.
//
// The one at the foot has its own room under the last block, so that at the
// end of a long panel nothing is left beneath it. What a key gives the focus
// to is scrolled clear of both rows, whole, since the control of a question is
// the whole of its row; and the two controls on them, which nothing covers,
// have scroll margins that say so, or a key that came to either would scroll
// the panel for it.
//
// Its one status line says how a read of it goes, and else what one last
// changed in the day that it shows, since nobody would hear that otherwise, and
// says each change once; on the page, where it would be said over whatever is read
// there, nothing says it.
//
// Read for the first time, it has the shapes of what it will hold in place of
// its blocks. Once the control at its head has gone, as the answer that fills
// the panel takes it away, or as the panel itself goes, a focus that was on it
// is on the title.
//
// It is open for as long as it is on the page, and says by `close` that it
// has closed, by `retry` that it is to be read again, by `reply` which of its
// questions was pressed, one event whether that is only asked or is quoted
// already, and which file in it was: by `view` a picture, and by `read` Markdown
// or text, with how far the panel was scrolled. It does none of these itself, and
// stays open. toRow() gives the focus back to a file's row, and brings that into
// the open; or to the title, where the row is there no more or opens no more: as
// what the file opened in closes over the panel, and by backToRow(), which brings
// the panel back to where it stood as a file was opened to be read, scrolled as
// it was. It rises as it opens, so that no place is measured in the window.
import { RotateCwIcon } from '@lucide/vue'
import { useResizeObserver } from '@vueuse/core'
import { computed, onUpdated, provide, reactive, ref, shallowRef, useTemplateRef, watch } from 'vue'
import { OPEN_PART, type OpenPart } from '@/components/ui/block'
import { Button } from '@/components/ui/button'
import { Dialog, DialogBody, DialogClose, DialogTitle } from '@/components/ui/dialog'
import { Glass } from '@/components/ui/glass'
import { Spinner } from '@/components/ui/spinner'
import { drawnBlocks, onlyLine, stateFirst, type HeldPanel } from '../lib/dashboard'
import type { AttachedFile } from '../lib/files'
import { asOfWords, changeSaid, secondLine } from '../lib/glance'
import { usePanelGlance } from '../lib/panel-glance'
import type { PanelStanding } from '../lib/panel-standing'
import { W, isolated } from '../lib/words'
import DashboardBlock from './DashboardBlock.vue'
import PanelSays from './PanelSays.vue'
import PanelShapes from './PanelShapes.vue'

const props = withDefaults(defineProps<{ panel: HeldPanel; now: Date; agent?: string; takesReplies?: boolean; quoted?: readonly number[]; retries?: boolean }>(), { agent: '', quoted: () => [], retries: true })
const emit = defineEmits<{ close: []; retry: []; reply: [number: number]; view: [file: AttachedFile]; read: [file: AttachedFile, scrolled: number] }>()
const D = W.dashboard

const { glance, isFirstRead, status } = usePanelGlance(props)
// Whether what leads is the state of the panel's tool; and the panel's one
// line, where that is all it holds.
const isOfATool = computed(() => stateFirst(props.panel) !== null)
const line = computed(() => onlyLine(props.panel))

// What is said large, and the line under it: where a tool comes from, and
// the panel's one line; or what is said of a time, and the time; or what the
// panel says of itself while it holds nothing.
const says = computed(() => {
  const { lead, kind } = glance.value
  if (lead.kind === 'nothing' && lead.invites !== null) return { text: lead.text, line: lead.invites }
  if (lead.kind !== 'status') return line.value === null ? null : { text: line.value, line: '' }
  if (isOfATool.value) return { text: lead.text, line: [kind && D.kindOf[kind], line.value && isolated(line.value)].filter(Boolean).join(D.between) }
  return { text: lead.text, line: secondLine(lead) }
})
const blocks = computed(() => (line.value === null ? drawnBlocks(props.panel).slice(says.value ? 1 : 0) : []))
const age = computed(() => glance.value.asOf && asOfWords(glance.value.asOf, props.now))

// What was last changed in it, said until something is again, or until `status` says
// anything, and not again after that. A reading that changed nothing leaves it
// there, since that may follow at once on the one that did, before it was heard. A
// line that comes to say what it says already is not heard, so a change in the words
// of the one before it ends in a space, which nobody hears.
const changed = ref('')
const ANEW = '\u00a0'
watch(() => props.panel, (panel, before) => {
  if (panel.blocks === before.blocks) return
  const words = changeSaid(before, panel)
  if (words) changed.value = words === changed.value ? words + ANEW : words
})
watch(status, (words) => {
  if (words) changed.value = ''
})
// Whether `status` says why, which is then at the head for the eye alone, so
// that it is heard once.
const isWhySaid = computed(() => glance.value.failure !== null && status.value === glance.value.failure)

// Whether it was asked for again here for nothing; and what is to be done then.
const isTried = ref(false)
watch([isWhySaid, () => glance.value.failure], ([isSaid, why], [, before]) => (isTried.value = isSaid || (isTried.value && why !== null && why === before)), { immediate: true })
const advice = computed(() => {
  const { advice } = glance.value
  return advice && (advice.atOnce || isTried.value || !props.panel.blocks.length) ? advice.says : null
})

// Whether more than STILL points of it have passed under the row at its head,
// and under the one at its foot; and what of it is in the open.
const STILL = 8
const isPassing = reactive({ head: false, foot: false })
const body = useTemplateRef<InstanceType<typeof DialogBody>>('body')
const content = useTemplateRef<HTMLElement>('content')
const rowAtHead = useTemplateRef<HTMLElement>('rowAtHead')
const rowAtFoot = useTemplateRef<HTMLElement>('rowAtFoot')
const openPart = shallowRef<OpenPart | null>(null)
provide(OPEN_PART, openPart)
const scroller = () => body.value!.$el as HTMLElement
function readEdges() {
  const { scrollTop, scrollHeight, clientHeight } = scroller()
  isPassing.head = scrollTop > STILL
  isPassing.foot = scrollHeight - clientHeight - scrollTop > STILL
  const { top, bottom } = scroller().getBoundingClientRect()
  openPart.value = {
    top: isPassing.head ? rowAtHead.value!.getBoundingClientRect().bottom : top,
    bottom: isPassing.foot ? rowAtFoot.value!.getBoundingClientRect().top : bottom,
  }
}
useResizeObserver([body, content], readEdges)
onUpdated(readEdges)

// Whether the panel can be asked for again. Before that control goes the title
// has its focus, so that it is never on nothing.
const hasControl = computed(() => glance.value.failure !== null && props.retries)
const title = useTemplateRef<InstanceType<typeof DialogTitle>>('title')
const control = useTemplateRef<InstanceType<typeof Button>>('control')
watch(hasControl, (isThere) => {
  if (!isThere && control.value && document.activeElement === control.value.$el) (title.value!.$el as HTMLElement).focus({ preventScroll: true })
})

function toRow(file: string) {
  const link = [...scroller().querySelectorAll<HTMLElement>('a[data-key]')].find(({ dataset }) => dataset.key === file)
  ;(link ?? (title.value!.$el as HTMLElement)).focus({ preventScroll: true })
  link?.scrollIntoView({ block: 'nearest' })
}
defineExpose({
  toRow,
  backToRow({ file, scrolled }: Pick<PanelStanding, 'file' | 'scrolled'>) {
    scroller().scrollTop = scrolled
    toRow(file)
  },
})

// The row at either edge; and its fade, which is whole up to --half before the
// row's end, half as much there, and gone --half past it. As far as it is whole
// its ::before takes what is pressed there.
const ROW = 'group/row pointer-events-none sticky z-top flex-none'
const FADE = 'absolute inset-x-0 [--whole:calc(100%-var(--half)*2)] from-popover from-(percentage:--whole) to-transparent transition-opacity duration-fast group-data-still/row:opacity-0 motion-reduce:transition-none before:absolute before:inset-x-0 before:h-(--whole) group-not-data-still/row:before:pointer-events-auto'
</script>

<template>
  <Dialog
    open
    scrim-closes
    data-testid="panel-dialog"
    class="rounded-panel max-md:right-[max(--spacing(2),env(safe-area-inset-right))] max-md:bottom-0 max-md:left-[max(--spacing(2),env(safe-area-inset-left))] max-md:mb-2 max-md:max-h-[calc(100dvh-env(safe-area-inset-top)-var(--spacing)*4)] dark:[--color-border-subtle:var(--color-border)] [--beside:calc(var(--spacing-target)+--spacing(6))] [--head:calc(var(--spacing-target)+--spacing(7.5))] [--under:max(--spacing(3.5),env(safe-area-inset-bottom)-var(--spacing)*2)] [--foot:calc(var(--spacing-target)+var(--under)+--spacing(4))] [--half:--spacing(2)] md:[--foot:--spacing(4)]"
    @update:open="emit('close')"
  >
    <DialogBody ref="body" data-testid="panel-body" class="scroll-pt-(--head) scroll-pb-(--foot) px-0 pb-0 md:px-2" @scroll.passive="readEdges">
      <div ref="content" class="flex flex-col">
        <div data-testid="panel-head" :class="['px-4 pt-5 pb-3.5', hasControl ? 'pr-(--beside) md:pr-[calc(var(--beside)*2)]' : 'md:pr-(--beside)']">
          <DialogTitle ref="title"><bdi>{{ panel.title }}</bdi></DialogTitle>
          <p data-testid="panel-status" class="sr-only" role="status">{{ status || changed }}</p>
          <p v-if="glance.failure" data-testid="panel-why" class="text-sm text-destructive wrap-anywhere"><span :aria-hidden="isWhySaid || undefined">{{ glance.failure }}</span> <span v-if="age && !isOfATool" class="inline-block text-muted-foreground">{{ age }}</span></p>
          <p v-else-if="age && !isOfATool" data-testid="panel-age" class="text-sm text-muted-foreground">{{ age }}</p>
          <p v-if="advice" data-testid="panel-advice" class="mt-1 text-sm text-pretty text-muted-foreground wrap-anywhere"><bdi>{{ advice }}</bdi></p>
        </div>
        <!-- Heard after why it is there, and drawn at the head, taking no room
             there. From a tablet's width what closes the panel stands on it. -->
        <div ref="rowAtHead" :data-still="isPassing.head ? undefined : ''" :class="[ROW, 'top-0 order-first -mb-[calc(var(--head)-var(--half))] flex h-[calc(var(--head)-var(--half))] items-start justify-end px-4 pt-3.5 md:pr-(--beside)']">
          <div data-testid="panel-head-fade" aria-hidden="true" :class="[FADE, 'top-0 -bottom-(--half) bg-linear-to-b before:top-0']" />
          <Button v-if="hasControl" ref="control" data-testid="panel-refresh" class="pointer-events-auto scroll-mt-[calc(var(--head)*-1)] scroll-mb-(--head)" variant="outline" size="round" type="button" :aria-label="D.refresh(panel.title)" :aria-disabled="panel.refreshing ? 'true' : undefined" @click="emit('retry')"><Spinner v-if="panel.refreshing" /><RotateCwIcon v-else aria-hidden="true" /></Button>
        </div>

        <PanelShapes v-if="isFirstRead" :awaits="panel.awaits" :rows="panel.rows ?? undefined" />
        <template v-else>
          <PanelSays v-if="says" :mark="glance.mark" :kind="glance.kind" :icon="glance.icon" :ground="glance.ground" :text="says.text" :line="says.line" :old="glance.old" />
          <div v-if="blocks.length" :class="says && 'border-t border-border-subtle'">
            <p v-if="age && isOfATool" data-testid="panel-age" class="px-4 pt-3 text-sm text-muted-foreground">{{ age }}</p>
            <div class="divide-y divide-border-subtle"><DashboardBlock v-for="(block, index) in blocks" :key="index" :block="block" :now="now" :agent="agent" :takes-replies="takesReplies" :quoted="quoted" :old="panel.failure !== null" opens @reply="(number) => emit('reply', number)" @view="(file) => emit('view', file)" @read="(file) => emit('read', file, scroller().scrollTop)" /></div>
          </div>
          <p v-else-if="!says && glance.lead.kind === 'nothing' && glance.failure === null" data-testid="panel-nothing" class="px-4 pt-1 text-sm text-muted-foreground">{{ D.nothing }}</p>
        </template>

        <!-- The room under the last block is the row's. On a phone the end of
             its fade lies over that block's own. -->
        <div ref="rowAtFoot" :data-still="isPassing.foot ? undefined : ''" :class="[ROW, 'bottom-0 h-[calc(var(--foot)-var(--half))] md:mt-(--half)']">
          <div data-testid="panel-foot-fade" aria-hidden="true" :class="[FADE, '-top-(--half) bottom-0 bg-linear-to-t before:bottom-0']" />
        </div>
        <!-- What closes it, last in the order of the focus at every width: on
             the row at the foot on a phone, and from a tablet's width on the
             one at the head. -->
        <div class="sticky z-top flex-none self-end max-md:bottom-(--under) max-md:-mt-[calc(var(--spacing-target)+var(--under))] max-md:mr-3.5 max-md:mb-(--under) md:top-3.5 md:order-first md:mr-1.5 md:-mb-(--spacing-target)">
          <Glass><DialogClose data-testid="panel-close" class="max-md:scroll-mt-(--foot) max-md:scroll-mb-[calc(var(--foot)*-1)] md:scroll-mt-[calc(var(--head)*-1)] md:scroll-mb-(--head)" :label="D.close" /></Glass>
        </div>
      </div>
    </DialogBody>
  </Dialog>
</template>
