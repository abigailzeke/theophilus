<script setup lang="ts">
// PictureViewer: a picture of the conversation, full screen, in the
// browser's own modal dialog, opened from the App's root while `file` is
// given, named for a screen reader by its file's name, isolated, which it
// draws nowhere. The browser keeps the focus inside it and returns it, when it
// closes, to where it was, the picture's tile; where a browser leaves it
// on the page, the App gives it back there, as PermissionDialog does. It
// closes by its control, at its upper right inside the screen's safe
// area, which has the focus as it opens, and by Escape, and says so by
// `close`. Beside that control stands the share control, which shares the
// picture as lib/open.ts shares any file: to the share sheet, its bytes
// read as the tap begins, or in a new tab; where its bytes could not be
// read, a band at the foot says so.
//
// The picture is fitted to the screen on the page's own ground, below a
// phone's status area, which it never enters, so that the clock can be read
// whatever the picture and however large it is zoomed. It zooms, as
// lib/zoom.ts reckons it: by a pinch, two fingers apart or together about
// where they are; by a double tap, to two and a half times about the tap
// and back; and by a pinch on a trackpad, which a browser gives as a wheel
// with Control held. Zoomed, a drag moves it. The browser's own pinch and
// scroll are kept off it. A double tap's zoom is drawn over the theme's
// base time, at once under reduced motion; a pinch's and a drag's follow
// the fingers.
import { CircleAlertIcon, XIcon } from '@lucide/vue'
import { computed, nextTick, ref, watch } from 'vue'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { ShareControl } from '@/components/ui/share'
import type { AttachedFile } from '../lib/files'
import { shared, sharingOf, warm } from '../lib/open'
import { FITTED, moved, pinched, toggled, transformOf, zoomedAt, type Point, type Size, type View } from '../lib/zoom'
import { isolated, W } from '../lib/words'

const props = defineProps<{ file: AttachedFile | null }>()
const emit = defineEmits<{ close: [] }>()

// The browser's modal dialog sits in the middle of the window by its own
// styles: here it is the whole window, and the picture's frame all of it
// below a phone's status area.
const PLACE = 'm-0 size-full max-h-none max-w-none overflow-hidden bg-background p-0 pt-[env(safe-area-inset-top)] text-foreground outline-none backdrop:bg-background'
// A tap: at most this long and this far, and a double tap two of them at
// most this far apart in time and place.
const TAP_MS = 300
const TAP_MOVE = 10
const TWICE_MS = 300
const TWICE_MOVE = 30

// The id of the dialog's name.
const NAME_ID = 'picture-viewer-name'

const dialog = ref<HTMLDialogElement | null>(null)
const frame = ref<HTMLElement | null>(null)
const picture = ref<HTMLImageElement | null>(null)
const view = ref<View>(FITTED)
// Whether the view glides to its next, as a double tap's does.
const gliding = ref(false)
const transform = computed(() => ({ transform: transformOf(view.value) }))
// The element that held the focus as the viewer opened.
let before: HTMLElement | null = null
// What the share control does on this device, and whether the picture's
// bytes could not be read to share it.
const sharing = computed(() => (props.file ? sharingOf(props.file) : 'tab'))
const unshared = ref(false)
function warmShare() {
  if (props.file && sharing.value === 'share') void warm(props.file)
}
function shareIt(event: MouseEvent) {
  if (!props.file) return
  unshared.value = false
  void shared(event, props.file).then((read) => {
    unshared.value = !read
  })
}

watch(
  () => props.file?.address ?? null,
  (address) => {
    const element = dialog.value
    if (!element) return
    view.value = FITTED
    unshared.value = false
    if (address === null) {
      if (element.open) element.close()
      return
    }
    if (!element.open) {
      const focused = document.activeElement
      before = focused instanceof HTMLElement && focused !== document.body ? focused : null
      element.showModal()
    }
  },
  { flush: 'post' },
)

function closed() {
  const kept = before
  before = null
  emit('close')
  void nextTick(() => {
    if (document.activeElement === document.body && kept?.isConnected) kept.focus({ preventScroll: true })
  })
}

// The sizes the view is held to: the picture as fitted, and the frame.
function sizes(): { picture: Size; frame: Size; centre: Point } | null {
  const shown = picture.value
  const around = frame.value?.getBoundingClientRect()
  if (!shown || !around) return null
  return {
    picture: { width: shown.offsetWidth, height: shown.offsetHeight },
    frame: { width: around.width, height: around.height },
    centre: { x: around.left + around.width / 2, y: around.top + around.height / 2 },
  }
}
const from = (centre: Point, x: number, y: number): Point => ({ x: x - centre.x, y: y - centre.y })

// The pointers down on the picture, where each now is; a pinch's start;
// and the last tap, for a double tap.
const pointers = new Map<number, { x: number; y: number; downAt: number; downX: number; downY: number }>()
let pinch: { view: View; apart: number; middle: Point } | null = null
let lastTap: { at: number; x: number; y: number } | null = null

function twoOf() {
  const [a, b] = [...pointers.values()]
  return { apart: Math.hypot(a.x - b.x, a.y - b.y), middle: { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 } }
}

function down(event: PointerEvent) {
  frame.value?.setPointerCapture?.(event.pointerId)
  pointers.set(event.pointerId, { x: event.clientX, y: event.clientY, downAt: event.timeStamp, downX: event.clientX, downY: event.clientY })
  gliding.value = false
  const measured = sizes()
  if (pointers.size === 2 && measured) {
    const two = twoOf()
    pinch = { view: view.value, apart: two.apart, middle: from(measured.centre, two.middle.x, two.middle.y) }
  }
}

function move(event: PointerEvent) {
  const held = pointers.get(event.pointerId)
  const measured = sizes()
  if (!held || !measured) return
  const by = { x: event.clientX - held.x, y: event.clientY - held.y }
  held.x = event.clientX
  held.y = event.clientY
  if (pinch && pointers.size >= 2) {
    const two = twoOf()
    view.value = pinched(pinch.view, pinch, { apart: two.apart, middle: from(measured.centre, two.middle.x, two.middle.y) }, measured.picture, measured.frame)
  } else if (pointers.size === 1 && view.value.scale > 1) {
    view.value = moved(view.value, by, measured.picture, measured.frame)
  }
}

function up(event: PointerEvent) {
  const held = pointers.get(event.pointerId)
  pointers.delete(event.pointerId)
  if (pointers.size < 2) pinch = null
  if (!held || event.type !== 'pointerup' || pointers.size) return
  const tapped = event.timeStamp - held.downAt <= TAP_MS && Math.hypot(event.clientX - held.downX, event.clientY - held.downY) <= TAP_MOVE
  if (!tapped) {
    lastTap = null
    return
  }
  const twice = lastTap && event.timeStamp - lastTap.at <= TWICE_MS && Math.hypot(event.clientX - lastTap.x, event.clientY - lastTap.y) <= TWICE_MOVE
  lastTap = twice ? null : { at: event.timeStamp, x: event.clientX, y: event.clientY }
  const measured = sizes()
  if (!twice || !measured) return
  gliding.value = true
  view.value = toggled(view.value, from(measured.centre, event.clientX, event.clientY), measured.picture, measured.frame)
}

// A trackpad's pinch, as a wheel with Control held.
function wheel(event: WheelEvent) {
  if (!event.ctrlKey) return
  event.preventDefault()
  const measured = sizes()
  if (!measured) return
  gliding.value = false
  view.value = zoomedAt(view.value, Math.exp(-event.deltaY / 100), from(measured.centre, event.clientX, event.clientY), measured.picture, measured.frame)
}
</script>

<template>
  <dialog ref="dialog" data-testid="picture-viewer" :class="PLACE" :aria-labelledby="NAME_ID" @close="closed">
    <span :id="NAME_ID" data-testid="viewer-name" class="sr-only"><bdi>{{ props.file?.name }}</bdi></span>
    <div
      ref="frame"
      data-testid="viewer-frame"
      class="flex size-full touch-none items-center justify-center overflow-hidden select-none"
      @pointerdown="down"
      @pointermove="move"
      @pointerup="up"
      @pointercancel="up"
      @wheel="wheel"
    >
      <img
        v-if="props.file"
        ref="picture"
        data-testid="viewer-picture"
        :src="props.file.address"
        :width="props.file.width ?? undefined"
        :height="props.file.height ?? undefined"
        :alt="isolated(props.file.name)"
        draggable="false"
        class="h-auto max-h-full w-auto max-w-full"
        :class="gliding && 'transition-transform duration-base ease-standard motion-reduce:transition-none'"
        :style="transform"
      />
    </div>
    <div data-testid="viewer-controls" class="absolute top-[max(--spacing(2),env(safe-area-inset-top))] right-[max(--spacing(2),env(safe-area-inset-right))] flex">
      <ShareControl
        v-if="props.file"
        data-testid="viewer-share"
        :href="props.file.address"
        :opens="sharing"
        :aria-label="sharing === 'share' ? W.files.share(props.file.name) : W.files.openInTab(props.file.name)"
        @pointerdown="warmShare"
        @click="shareIt"
      />
      <Button data-testid="viewer-close" variant="outline" size="round" :aria-label="W.files.close" autofocus @click="dialog?.close()">
        <XIcon />
      </Button>
    </div>
    <Alert
      v-if="unshared && props.file"
      data-testid="viewer-unshared"
      variant="destructive"
      role="alert"
      class="absolute right-[max(--spacing(4),env(safe-area-inset-right))] left-[max(--spacing(4),env(safe-area-inset-left))] bottom-[max(--spacing(4),env(safe-area-inset-bottom))] mx-auto w-auto max-w-column-form"
    >
      <CircleAlertIcon />
      <AlertDescription class="wrap-anywhere">{{ W.files.notOpened(props.file.name) }}</AlertDescription>
    </Alert>
  </dialog>
</template>
