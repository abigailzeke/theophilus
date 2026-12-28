<script setup lang="ts">
// DashboardPage: the dashboard as one page, on a phone and on a laptop alike:
// a tile for each panel that is shown, on the kit's wall (ui/wall), to be read
// and, where the page `arranges`, to be arranged where they stand. It draws the
// dashboard it is given (lib/dashboard.ts) and says what the user asks of it,
// one thing at a time. Of its own it holds which panel is picked, and nothing
// of any: no copy of them, of their order or of whether one is shown. So a
// change is drawn once whoever holds the page gives it back, as that does at
// once, and one that is not taken is never drawn; and no panel is known here
// from another.
//
// Read, a press on a tile says `open`, and one on a question its number, by
// `reply`. A finger that rests on a tile lifts it, and says `edit`, by which
// the page is arranged with that tile still in the hand, as Edit in its top
// does without one (DashboardTop.vue). Arranged, nothing in a tile answers, and
// one control over each picks it. The one picked, by a press or by being let
// go, is moved, sized and hidden from the bar at the thumb
// (DashboardArrange.vue), and what is not shown stands under the tiles
// (DashboardNotShown.vue). What a drag does the bar does by single presses,
// and the keyboard alone does all of it. Every order asked for is that of all
// the panels as they were given, with one of them moved (lib/arrange.ts).
//
// The page says one thing at a time, in one notice with one control. Several
// tiles that could not be read are said once, and so is a server that was not
// reached, which every panel knows of itself, those that are not shown among
// them: each tile then leaves that to the page. While all of it is being asked
// for again (`refreshing`), the notice's control is held, and says so. That a
// change was not kept is said in place of how many tiles could not be read, each
// of which has its own mark, and together with a server that was not reached:
// what asks for the change again asks for all of it, since the whole dashboard
// is its answer.
// Of a panel that has gone nothing is asked for again: that it has gone is said
// by its title, with no control, and goes as the user goes on (`noted`). While
// the server is not reached that alone is said, with its own Retry, and what has
// gone once it is reached (lib/dashboard.ts, saidOf).
// As the page is read the notice stands over the tiles, and while it is arranged
// at the page's foot, so that nothing that comes or goes there moves a tile. One
// that came there stays there until it goes, after Done too, and so does one
// that is of a change.
//
// What scrolls is the holder's, and holds nothing but the page. It is an
// element and not the window, since by its edges the hand knows where the page
// is to move (lib/drag.ts). It has a height of its own, reaches the foot of
// the screen, and has no padding there: the page keeps the room at its foot
// itself, clear of a phone's home indicator, under its last tile as under the
// bar. And its scroll padding above is the height of the top that it passes
// under, as the App's frame gives it (App.vue), by which the browser and the
// hand know where what is seen of the page begins.
//
// The page moves as the user scrolls it, as a tile is carried to its edge, and
// where one picked, moved or shown by a press has to be brought clear of the
// top and of the bar; and by nothing else, an answer that comes late among it.
// A browser that scrolls to hold still what it shows is told to hold still none
// of it. And a page scrolled to its end never becomes shorter there by a change
// of its own (lib/kept-height.ts), but as arranging ends, which leaves it at its
// last tile. As the page is read, though, a notice that comes over the tiles
// takes them down, and lets them up again as it goes, or, where it went while
// the page was arranged, as that ends.
//
// The focus stays with what has it, or goes to what takes its place
// (lib/kept-focus.ts): from a tile that has gone to the next, or the last
// before it, or to the first panel that is not shown; and from the control that
// showed a panel to its tile.
import { useResizeObserver } from '@vueuse/core'
import { computed, nextTick, ref, useTemplateRef, watch } from 'vue'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { Wall, type Thing } from '@/components/ui/wall'
import { orderOf, type Move } from '../lib/arrange'
import { useColumns } from '../lib/columns'
import { isOfGone, isSilent, saidOf, type DashboardPhase, type HeldPanel, type NotKept, type PanelSize } from '../lib/dashboard'
import { asOfWords, glanceOf } from '../lib/glance'
import { useKeptFocus, type Heir } from '../lib/kept-focus'
import { useKeptHeight } from '../lib/kept-height'
import { acrossOf, heightOf } from '../lib/panel-glance'
import { idsOf } from '../lib/place'
import { W, isolated, sentenceFor } from '../lib/words'
import DashboardArrange from './DashboardArrange.vue'
import DashboardNotShown from './DashboardNotShown.vue'
import DashboardTile from './DashboardTile.vue'
import PageNotice from './PageNotice.vue'

// A question by the panel that holds it and its number there.
export interface PanelQuestion {
  panel: string
  number: number
}
const props = withDefaults(defineProps<{
  // The dashboard, as createDashboard() holds it.
  phase: DashboardPhase
  failure: string | null
  panels: readonly HeldPanel[]
  now: Date
  agent: string
  // Whether a question can be pressed, and those that stand in the message.
  takesReplies?: boolean
  quoted?: readonly PanelQuestion[]
  // Whether arranging is offered at all, and whether it is going on.
  arranges?: boolean
  arranging?: boolean
  // Whether the whole dashboard is being asked for again.
  refreshing?: boolean
  // The last change that was not kept, or null.
  notKept?: NotKept | null
}>(), { quoted: () => [], notKept: null })
const emit = defineEmits<{
  open: [id: string]
  reply: [question: PanelQuestion]
  retry: []
  edit: []
  arrange: [order: readonly string[], id: string]
  size: [id: string, size: PanelSize]
  choose: [id: string, shown: boolean]
  again: []
  noted: []
}>()

const D = W.dashboard
// How long a finger rests to lift a tile, in milliseconds: as long as the
// system's own long press while the page is read, and less while it is
// arranged, where a tile has nothing else to open.
const LONG = 500
const SHORT = 250
// How many panels that could not be read are said once and for all.
const TOLD_ONCE = 2
// Why a change was not kept, in words, by what it was of; but for a server that
// was not reached, which the panels say for as long as that is so.
const NOT_KEPT = { panel: D.notSavedFor, size: D.notSavedFor, order: D.notArrangedFor }

const page = useTemplateRef<HTMLElement>('page')
const wall = useTemplateRef<InstanceType<typeof Wall>>('wall')
const bar = useTemplateRef<InstanceType<typeof DashboardArrange>>('bar')
const notShown = useTemplateRef<InstanceType<typeof DashboardNotShown>>('notShown')
const elementOf = (part: { $el: unknown } | null) => (part?.$el ?? null) as HTMLElement | null
// The place of each tile that is drawn.
const boxes = new Map<string, HTMLElement>()
function keepBox(id: string, box: HTMLElement | null) {
  if (box) boxes.set(id, box)
  else boxes.delete(id)
}
// A tile's one control: the one that picks it, or its title.
const controlOf = (id: string) => boxes.get(id)?.querySelector('button')

const tiles = computed(() => new Map(props.panels.filter(({ shown }) => shown).map((panel) => [panel.id, panel])))
const hidden = computed(() => props.panels.filter(({ shown }) => !shown))
const glances = computed(() => new Map(props.panels.map((panel) => [panel.id, glanceOf(panel, props.now)])))
const things = computed<Thing[]>(() => [...tiles.value.values()].map(({ id, size, rows }) => ({ id, across: acrossOf(size), down: heightOf(size, rows) })))

const isSame = <T>(one: readonly T[], other: readonly T[]) => one.length === other.length && one.every((each, at) => each === other[at])
// The numbers of each panel's questions that stand in the message: the same
// array for as long as they are the same.
const quotedOf = computed<Map<string, readonly number[]>>((before) => {
  const now = new Map<string, number[]>()
  for (const { panel, number } of props.quoted) now.set(panel, [...(now.get(panel) ?? []), number].sort((one, other) => one - other))
  return new Map([...now].map(([id, numbers]) => {
    const had = before?.get(id)
    return [id, had && isSame(had, numbers) ? had : numbers]
  }))
})

// The grid of the tiles' shapes, while the dashboard is read.
const shapes = useTemplateRef<HTMLElement>('shapes')
const columns = useColumns(shapes)

const isUnreached = computed(() => isSilent(props.panels))
const missed = computed(() => [...tiles.value.keys()].map((id) => glances.value.get(id)!).filter(({ failure }) => failure !== null))
// The change that was not kept, where it is to be said; and what the notice is
// of: that change, or that its panel has gone; the server, which was not reached
// for any panel; tiles that could not be read; or nothing.
const change = computed(() => saidOf(props.notKept, props.panels))
const about = computed(() => (change.value !== null ? (isOfGone(change.value) ? 'gone' : 'change') : isUnreached.value ? 'server' : missed.value.length >= TOLD_ONCE ? 'tiles' : null))
const isOfChange = computed(() => about.value === 'change' || about.value === 'gone')
// What its control asks for: the change again, or all of the dashboard; or
// nothing, of a panel that has gone.
const asks = computed(() => (about.value === 'gone' ? null : about.value === 'change' ? 'again' : 'retry'))
// What it says: of the server why that was not reached and when the last of the
// panels was read, after that a change was not kept where one was not.
const notice = computed(() => {
  if (about.value === null) return null
  if (about.value === 'gone') return D.gone(change.value!.title)
  if (isUnreached.value) {
    const last = props.panels.filter(({ unanswered }) => unanswered).reduce((one, other) => (Number(other.at) > Number(one.at) ? other : one))
    const why = glances.value.get(last.id)!.failure!
    return [about.value === 'change' && D.notSaved, why, last.at && `${asOfWords(last.at, props.now)}.`].filter(Boolean).join(' ')
  }
  if (about.value === 'change') return sentenceFor(change.value!.failure, NOT_KEPT[change.value!.of], D.notSaved)
  return missed.value.every(({ wasRead }) => wasRead) ? D.notRefreshedCount(missed.value.length) : D.notLoadedCount(missed.value.length)
})

const isArranging = computed(() => props.arranges && props.arranging && props.phase === 'shown')
const held = computed(() => wall.value?.held ?? null)
const hasBar = computed(() => isArranging.value && things.value.length > 0)
// Whether the notice stays at the foot until it goes: it came there, or is of a
// change. Any other has its place over the tiles again once arranging ends.
const isToStay = ref(false)
watch(about, (now) => (isToStay.value = now !== null && (isToStay.value || isOfChange.value || Boolean(isArranging.value))), { immediate: true })
const isNoticeAtFoot = computed(() => about.value !== null && (isArranging.value || isToStay.value))
const isNoticeAbove = computed(() => about.value !== null && !isNoticeAtFoot.value)
const hasFoot = computed(() => hasBar.value || isNoticeAtFoot.value)
// The panel picked, by its ID, which may be of one about to be shown.
const picked = ref<string | null>(null)
const panel = computed(() => tiles.value.get(picked.value ?? '') ?? null)
watch(panel, (now, was) => {
  if (!now && was?.id === picked.value) picked.value = null
})
// The order of all the panels that each single press would ask for.
const orders = computed<Record<Move, string[] | null>>(() => {
  if (!panel.value || !wall.value) return { first: null, earlier: null, later: null }
  const { id } = panel.value
  const { first, stepped } = wall.value
  const of = (order: readonly string[] | null) => orderOf(props.panels, order, id)
  return { first: of(first(id)), earlier: of(stepped(id, -1)), later: of(stepped(id, 1)) }
})

// What is said of a panel that has gone was seen, and goes, as the user goes on:
// as a press asks for anything else, a tile is lifted, or arranging begins or
// ends; but not what came while a tile was in the hand, before that is let go.
function goOn(isSeen = held.value === null) {
  if (about.value === 'gone' && isSeen) emit('noted')
}
function open(id: string) {
  goOn()
  emit('open', id)
}
function reply(question: PanelQuestion) {
  goOn()
  emit('reply', question)
}

// What is asked for is followed only as it is given back, which is at once: a
// tile that a press moves, sizes or shows is brought clear, and one that was
// moved is heard, where it now stands. So is one of a change that is asked for
// again. Of what is not taken, or is given later, when the user is at something
// else, neither is done.
const said = ref('')
async function follow(isGiven: () => boolean, then: () => void) {
  await nextTick()
  if (isGiven()) then()
}
const sayPlace = (id: string) => (said.value = D.spoken.of(isolated(tiles.value.get(id)!.title), D.place(wall.value!.drawn.indexOf(id) + 1, tiles.value.size)))
function arrange(id: string, order: readonly string[], byPress: boolean) {
  if (byPress) goOn()
  emit('arrange', order, id)
  void follow(() => isSame(idsOf(props.panels), order), () => {
    if (byPress) bringClear(id)
    sayPlace(id)
  })
}
function resize(id: string, size: PanelSize) {
  goOn()
  emit('size', id, size)
  void follow(() => tiles.value.get(id)?.size === size, () => bringClear(id))
}
function hide(id: string) {
  goOn()
  emit('choose', id, false)
}
function show(id: string) {
  goOn()
  picked.value = id
  emit('choose', id, true)
  void follow(() => tiles.value.has(id), () => bringClear(id))
}
// Of a change that is asked for again, the tile is followed that is moved or
// sized, or is not there yet, since it is to be shown. One that is to be hidden,
// or was moved or sized and is hidden by now, leaves none to follow.
function again(asked: NotKept) {
  const { of, id } = asked
  const isFollowed = tiles.value.has(id) === (of !== 'panel')
  if (isFollowed && isArranging.value) picked.value = id
  emit('again')
  if (isFollowed) void follow(() => props.notKept !== asked && tiles.value.has(id), () => {
    bringClear(id)
    if (of === 'order') sayPlace(id)
  })
}
// The notice's one control.
function retry() {
  if (asks.value === 'again') return again(props.notKept!)
  goOn()
  emit('retry')
}
// A tile that is still in the hand as arranging ends is put down first, so that
// no order is asked for after.
watch(isArranging, (now) => {
  goOn()
  if (now) return
  wall.value?.putBack()
  picked.value = null
  said.value = ''
})

// The tile in the hand is the one picked, whatever a second finger presses
// meanwhile.
let inHand = ''
function lifted(id: string) {
  goOn(true)
  picked.value = inHand = id
  if (!isArranging.value) emit('edit')
}
function dropped(order: readonly string[]) {
  picked.value = inHand
  const all = orderOf(props.panels, order, inHand)
  if (all) arrange(inHand, all, false)
}
// A press by a key goes on to the bar.
function pick(id: string, byKey: boolean) {
  picked.value = picked.value === id ? null : id
  if (picked.value === null) return
  void nextTick(() => {
    bringClear(id)
    if (byKey) bar.value?.control()?.focus({ preventScroll: true })
  })
}

// The room that a notice has over the tiles as arranging begins stays there,
// empty, for as long as that goes on, so that no tile moves as the notice goes
// to the foot, or from there, under one that may be in the hand. As arranging
// ends none is, and the room is closed.
const above = useTemplateRef<HTMLElement>('above')
const roomAbove = ref(0)
watch(isArranging, (now) => (roomAbove.value = now ? (above.value?.offsetHeight ?? 0) : 0))

// The room that the page's foot takes of what is seen, held on the page for
// whatever is brought into view there to be clear of, and none where there is
// no foot.
const foot = useTemplateRef<HTMLElement>('foot')
const holdFoot = () => page.value?.style.setProperty('--foot-height', `${foot.value?.offsetHeight ?? 0}px`)
useResizeObserver(foot, holdFoot, { box: 'border-box' })
watch(foot, holdFoot, { flush: 'post' })
function bringClear(id: string) {
  holdFoot()
  boxes.get(id)?.scrollIntoView({ block: 'nearest' })
}

const empty = useTemplateRef<HTMLElement>('empty')
const { keep: keepHeight, letGo: letGoOfHeight } = useKeptHeight(page, empty)
// Before each change that is the page's own is drawn, and no other, as it is
// read too, where an answer may come after Done: the wall says of a place that
// it gives to what is carried by itself. Done alone lets go of the height.
watch([() => props.phase, isArranging, () => props.panels, () => props.notKept, picked, held], ([, now], [phase, was]) => {
  if (was && !now) letGoOfHeight()
  else if (phase === 'shown') keepHeight()
})

function firstNotShown() {
  const section = elementOf(notShown.value)
  return section?.querySelector<HTMLElement>('[data-panel]') ?? section?.querySelector('button')
}
// What has the focus is about one panel, as its tile, the bar and what shows it
// are, or about none, as a notice is, whose place the page itself takes.
useKeptFocus(page, (had): Heir => {
  const id = had.closest<HTMLElement>('[data-panel]')?.dataset.panel ?? ''
  const isAtFoot = foot.value?.contains(had)
  const order = wall.value?.drawn ?? []
  const at = order.indexOf(id)
  const near = at < 0 ? [id] : [id, ...order.slice(at + 1), ...order.slice(0, at).reverse()]
  return () => {
    if (isAtFoot && panel.value) return bar.value?.control()
    const tile = near.find((each) => boxes.has(each))
    return (tile !== undefined && controlOf(tile)) || (!boxes.size && firstNotShown()) || page.value
  }
}, () => held.value !== null)
</script>

<template>
  <!-- What is kept from the eye is placed in the page, which scrolls with it. -->
  <div
    ref="page"
    data-testid="dashboard"
    tabindex="-1"
    :class="['relative mx-auto flex min-h-full w-full max-w-[80rem] flex-col pt-1.75 pr-[max(--spacing(4),env(safe-area-inset-right))] pl-[max(--spacing(4),env(safe-area-inset-left))] outline-none [overflow-anchor:none] max-[22rem]:pr-[max(--spacing(2.5),env(safe-area-inset-right))] max-[22rem]:pl-[max(--spacing(2.5),env(safe-area-inset-left))] md:pr-[max(--spacing(6),env(safe-area-inset-right))] md:pl-[max(--spacing(6),env(safe-area-inset-left))]', !hasFoot && 'pb-[calc(env(safe-area-inset-bottom)+--spacing(8))]']"
  >
    <template v-if="phase === 'reading'">
      <p class="sr-only" role="status">{{ D.loading }}</p>
      <!-- As many as fill the first screen, each as high as a small tile. -->
      <ul ref="shapes" data-testid="dashboard-loading" class="grid auto-rows-[var(--min-height-panel-row)] gap-panel" aria-hidden="true" :style="{ gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))` }">
        <li v-for="each in columns * 4" :key="each" class="row-span-2 flex flex-col rounded-panel bg-agent-tile p-4"><Skeleton class="h-3 w-20" /><Skeleton class="mt-auto h-7 w-24" /><Skeleton class="mt-2.5 h-3 w-28" /></li>
      </ul>
    </template>

    <div v-else-if="phase === 'failed'" class="mx-auto grid w-full max-w-column-form flex-1 place-items-center">
      <PageNotice data-testid="dashboard-failed" :says="sentenceFor(failure ?? '', D.failedFor, D.failed)" @retry="emit('retry')" />
    </div>

    <template v-else>
      <div ref="above" class="flow-root" :style="{ minHeight: `${roomAbove}px` }">
        <PageNotice v-if="notice !== null && isNoticeAbove" data-testid="dashboard-notice" :says="notice" :busy="refreshing" class="mb-[var(--gap-panel)]" @retry="retry" />
      </div>
      <Wall
        v-if="things.length"
        ref="wall"
        v-slot="{ id, held: isHeld, across }"
        :things="things"
        :rest="!arranges ? null : isArranging ? SHORT : LONG"
        :by-mouse="isArranging"
        @lift="lifted"
        @carry="keepHeight"
        @drop="dropped"
      >
        <DashboardTile
          :ref="(tile) => keepBox(id, elementOf(tile as { $el: unknown } | null))"
          :panel="tiles.get(id)!"
          :now="now"
          :agent="agent"
          :takes-replies="takesReplies"
          :quoted="quotedOf.get(id)"
          :told="isUnreached"
          :across="across"
          :held="isHeld"
          :arranging="isArranging"
          :picked="id === picked"
          @open="open"
          @reply="reply"
          @pick="pick"
        />
      </Wall>
      <div v-else class="flex min-h-target items-center justify-between gap-3 pl-1 text-sm text-muted-foreground">
        <p data-testid="dashboard-empty">{{ D.empty }}</p>
        <Button v-if="arranges && !arranging" variant="ghost" type="button" class="bg-agent-tile" :aria-label="D.editNamed" @click="emit('edit')">{{ D.edit }}</Button>
      </div>

      <DashboardNotShown v-if="isArranging && hidden.length" ref="notShown" :panels="hidden" :agent="agent" class="mt-5 [&_button]:scroll-mt-1.75 [&_button]:scroll-mb-[var(--foot-height)]" @show="show" />
      <!-- What the page has at its foot, past the room of what stands there,
           for as long as it is kept higher than what it holds. -->
      <div class="relative flex-1" aria-hidden="true"><div ref="empty" class="absolute inset-x-0 top-[var(--foot-height)] bottom-[calc(-1*var(--foot-height))]" /></div>
      <!-- At the foot of what is seen of the page, over what passes there, and
           at the page's end after the last of it. Where it is as high as what
           is seen it goes beneath the top, as a tile does, so that Done is
           always there to be pressed. A press beside what stands in it is on
           what is beneath. While a tile is in the hand none of it is drawn, and
           its room is kept. Drawn again, its controls can be seen, pressed and
           given the focus at once, where one that had only been made invisible
           could take none before the next frame, since the kit's button passes
           over to every look it is given. -->
      <div v-if="hasFoot" ref="foot" data-testid="dashboard-foot" class="pointer-events-none sticky bottom-0 z-5 mx-auto w-full max-w-96 pt-3 pb-[max(--spacing(3),env(safe-area-inset-bottom))]" :style="{ minHeight: held === null ? undefined : 'var(--foot-height)' }">
        <div v-show="held === null" class="flex flex-col gap-2 *:pointer-events-auto">
          <PageNotice v-if="notice !== null && isNoticeAtFoot" :data-testid="isOfChange ? 'dashboard-refused' : 'dashboard-notice'" :says="notice" :retries="asks !== null" :busy="refreshing && asks === 'retry'" class="shadow-lg" @retry="retry" />
          <DashboardArrange
            v-if="hasBar"
            ref="bar"
            :data-panel="panel?.id"
            :panel="panel"
            :orders="orders"
            @arrange="(order) => arrange(panel!.id, order, true)"
            @size="(size) => resize(panel!.id, size)"
            @hide="hide(panel!.id)"
            @leave="controlOf(panel!.id)?.focus({ preventScroll: true })"
          />
        </div>
      </div>
    </template>
    <p data-testid="dashboard-said" class="sr-only" role="status">{{ said }}</p>
  </div>
</template>
