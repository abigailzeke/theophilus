// A thing taken in the hand and carried, by a finger or by a mouse. It knows
// elements and points, and nothing of what a thing is or of where it may
// stand: of one that is carried it says how far it has come, and which place
// that brings it to is for whoever holds the wall.
//
// A finger's first movement is the page's, which scrolls as it always does.
// A finger that rests on a thing for as long as it is asked to, within SLACK
// points of where it came down, lifts it, and from then on the page is still
// and the thing follows. A finger that goes sooner is a press, and the
// thing's own, and a second finger beside it ends the rest. A mouse has no
// page to scroll by, and lifts a thing once it has moved PULL points with it.
//
// A drag begins only once the finger has gone more than SLACK points from where
// it lifted the thing, since a hand that only trembles has moved nothing. Until
// then the thing is carried nowhere, and nobody is told that it is, whatever the
// wall does under it: it is drawn under the finger, and its place is its own.
// Once the finger has gone the thing is carried wherever it goes, and where it
// comes back too.
//
// Near the upper or the lower edge of what scrolls, the page moves under a thing
// that is carried, the faster the nearer, and by nothing else: a browser that
// scrolls to hold still what it shows, as something under a wall that grows, does
// not while a thing is held. Let go, the thing is dropped where it
// stands; Escape, or a gesture the system takes over, as for a call, puts it
// back.
//
// The one listener that can hold the page still is there before any touch
// begins, and is not passive: Safari has not honoured one that was added
// once a touch had begun (WebKit's bug 184250). It does nothing until a
// thing is lifted.
import { useEventListener } from '@vueuse/core'
import { nextTick, onScopeDispose, type Ref } from 'vue'
import { glide } from './motion'
import { underTop } from './viewport'

// A place on the screen or on the wall, in points.
export interface Point {
  x: number
  y: number
}

const SLACK = 10
const PULL = 4
// The edges the page moves by: how deep each is, and its most speed, in
// points a second. The upper one begins where what scrolls comes out from
// under the App's top.
const EDGE = 72
const SPEED = 900
// A thing in the hand is a little larger than on the wall, and never higher
// than this share of the window, so that the finger still sees the wall, nor
// smaller than half its size.
const LIFTED = 1.03
const SHARE = 0.5
const LEAST = 0.5
// How far past the wall's edges it may stand: enough to be seen as held, and
// never so far that it makes the page wider or longer than the wall.
const PAST = 8
// How long after a finger or a mouse lets go the browser's press of it may
// come, in milliseconds.
const PRESS_WITHIN = 60

// A thing as it stands: its ID, the element that is its place, and the part
// in it that is carried away from there.
export interface Standing {
  id: string
  place: HTMLElement
  part: HTMLElement
}

export interface Carrying {
  // What the things stand on, and the thing that a press on `target` falls on.
  wall: Ref<HTMLElement | null>
  thingAt: (target: Node) => Standing | null
  // How long a finger rests to lift a thing, in milliseconds, or null where
  // none does; and whether a mouse lifts one.
  rest: () => number | null
  byMouse: () => boolean
  lift: (id: string) => void
  // How high the one lifted is by itself, and not as its place stretched it.
  ownHeight: (id: string) => number
  // How far the thing in the hand has come on the wall from where it was
  // lifted, told in each frame once the finger has gone from there: nowhere,
  // where that is back.
  carry: (by: Point) => void
  drop: () => void
  putBack: () => void
}

// A press that may yet lift a thing.
interface Near {
  thing: Standing
  pointer: number
  from: Point
  at: Point
  isMouse: boolean
  timer: number
}
interface Hand {
  thing: Standing
  pointer: number
  scroller: HTMLElement | null
  // Gives what scrolls back to the browser.
  free: () => void
  // Where the finger was on the screen as it lifted the thing, and whether it
  // has gone from there since; where it is; where on the thing it holds it;
  // where that point of the thing is drawn, which is under the finger unless
  // the finger has left the wall; and where on the wall it was as the thing was
  // lifted.
  from: Point
  hasGone: boolean
  at: Point
  grip: Point
  drawn: Point
  stood: Point
  size: { width: number; height: number }
  scale: number
}

const within = (least: number, most: number, to: number) => Math.max(least, Math.min(most, to))
const apart = (one: Point, other: Point) => Math.hypot(one.x - other.x, one.y - other.y)

// The nearest part round an element that has more to scroll to, up or down.
function scrollerOf(element: HTMLElement): HTMLElement | null {
  for (let at = element.parentElement; at; at = at.parentElement) if (/auto|scroll/.test(getComputedStyle(at).overflowY) && at.scrollHeight > at.clientHeight) return at
  return null
}

// Keeps the browser from moving what scrolls by itself, and returns what gives
// that back as it was.
function holdStill(scroller: HTMLElement | null): () => void {
  if (!scroller) return () => {}
  const { style } = scroller
  const { overflowAnchor } = style
  style.overflowAnchor = 'none'
  return () => (style.overflowAnchor = overflowAnchor)
}

// How fast what scrolls moves under a finger at `y`, from -1, up at its most
// speed, to 1, down at its most.
function pushAt(scroller: HTMLElement, y: number) {
  const { top, bottom } = scroller.getBoundingClientRect()
  return within(-1, 0, (y - top - underTop(scroller) - EDGE) / EDGE) + within(0, 1, (y - bottom + EDGE) / EDGE)
}

// Returns what puts back the thing in the hand, if there is one.
export function useDrag({ wall, thingAt, rest, byMouse, lift, ownHeight, carry, drop, putBack }: Carrying) {
  let near: Near | null = null
  let hand: Hand | null = null
  // The pointer that has lifted a thing, until it is let go.
  let lifter: number | null = null
  let frame = 0
  let before = 0

  function forget() {
    if (near) clearTimeout(near.timer)
    near = null
  }

  // Where the point a thing is held by is drawn for a finger at `at`. The
  // thing stays on the wall, so that one as wide as the page goes up and down
  // alone, and the page never grows by what is carried past its end.
  function drawnFor(at: Point, { grip, size, scale }: Pick<Hand, 'grip' | 'size' | 'scale'>): Point {
    const { left, top, right, bottom } = wall.value!.getBoundingClientRect()
    return {
      x: within(left - PAST, right + PAST - size.width * scale, at.x - grip.x * scale) + grip.x * scale,
      y: within(top - PAST, bottom + PAST - size.height * scale, at.y - grip.y * scale) + grip.y * scale,
    }
  }

  // Where a point of the screen is on the wall.
  function onWall({ x, y }: Point): Point {
    const { left, top } = wall.value!.getBoundingClientRect()
    return { x: x - left, y: y - top }
  }

  function take({ thing, pointer, from, at }: Near) {
    forget()
    // It may have gone while the finger rested, or the wall with it.
    if (!thing.place.isConnected) return
    const box = thing.place.getBoundingClientRect()
    lift(thing.id)
    const size = { width: box.width, height: ownHeight(thing.id) }
    const grip = { x: from.x - box.left, y: from.y - box.top }
    const scale = within(LEAST, LIFTED, (window.innerHeight * SHARE) / size.height)
    const drawn = drawnFor(from, { grip, size, scale })
    const scroller = scrollerOf(wall.value!)
    hand = { thing, pointer, scroller, free: holdStill(scroller), from: at, hasGone: false, at, grip, drawn, stood: onWall(drawn), size, scale }
    lifter = pointer
    Object.assign(thing.part.style, { width: `${size.width}px`, height: `${size.height}px`, transformOrigin: `${grip.x}px ${grip.y}px`, scale: String(scale) })
    wall.value!.setPointerCapture(pointer)
    getSelection()?.removeAllRanges()
    before = performance.now()
    frame = requestAnimationFrame(follow)
  }

  // How far the part in the hand is drawn from its place.
  function offPlace({ thing, drawn, grip }: Hand): Point {
    const box = thing.place.getBoundingClientRect()
    return { x: drawn.x - box.left - grip.x, y: drawn.y - box.top - grip.y }
  }

  // Each frame, for as long as the thing is held and its wall is on the page.
  async function follow(now: number) {
    if (!hand || !wall.value) return
    const { thing, scroller, hasGone, at, stood } = hand
    const push = scroller && hasGone ? pushAt(scroller, at.y) : 0
    if (push) scroller!.scrollTop += (push * SPEED * Math.min(50, now - before)) / 1000
    before = now
    hand.drawn = drawnFor(at, hand)
    if (hasGone) {
      const here = onWall(hand.drawn)
      carry({ x: here.x - stood.x, y: here.y - stood.y })
    }
    // Its place may be another now: the part is put in the hand from there,
    // once the wall is drawn so and before the frame is seen.
    await nextTick()
    if (!hand) return
    const { x, y } = offPlace(hand)
    thing.part.style.translate = `${x}px ${y}px`
    frame = requestAnimationFrame(follow)
  }

  // Lets go of the thing in the hand, `done` saying how, and lets it glide
  // from there to its place once the wall is drawn without it.
  async function letGo(done: () => void) {
    if (!hand) return
    cancelAnimationFrame(frame)
    const was = hand
    const { place, part } = was.thing
    // It stays over the others until it is home, as high as its place stood
    // while it was held.
    const { zIndex } = getComputedStyle(place)
    hand = null
    if (wall.value?.hasPointerCapture(was.pointer)) wall.value.releasePointerCapture(was.pointer)
    done()
    await nextTick()
    const { x, y } = offPlace(was)
    // The browser has laid the page out by now, and moves nothing for what the
    // wall has just done.
    was.free()
    const { transformOrigin } = part.style
    Object.assign(part.style, { width: '', height: '', scale: '', translate: '', transformOrigin: '' })
    glide(part, { translate: `${x}px ${y}px`, scale: String(was.scale), transformOrigin, zIndex })
  }

  // The press that a browser makes of a finger or a mouse that lifted a thing
  // and lets go is no press.
  function swallowPress() {
    const swallow = (event: Event) => {
      event.preventDefault()
      event.stopPropagation()
    }
    window.addEventListener('click', swallow, { capture: true, once: true })
    setTimeout(() => window.removeEventListener('click', swallow, { capture: true }), PRESS_WITHIN)
  }

  useEventListener(wall, 'pointerdown', (event: PointerEvent) => {
    forget()
    const thing = thingAt(event.target as Node)
    if (hand || !thing || !event.isPrimary || event.button !== 0) return
    const isMouse = event.pointerType === 'mouse'
    const wait = rest()
    if (isMouse ? !byMouse() : wait === null) return
    const at = { x: event.clientX, y: event.clientY }
    const press: Near = { thing, pointer: event.pointerId, from: at, at, isMouse, timer: 0 }
    if (!isMouse) press.timer = window.setTimeout(() => take(press), wait!)
    near = press
  })
  useEventListener(window, 'pointermove', (event: PointerEvent) => {
    const at = { x: event.clientX, y: event.clientY }
    if (hand?.pointer === event.pointerId) {
      hand.at = at
      hand.hasGone ||= apart(at, hand.from) > SLACK
    } else if (near?.pointer === event.pointerId) {
      near.at = at
      const gone = apart(at, near.from)
      // A mouse whose button came up unheard, as over a menu, holds nothing.
      if (near.isMouse && event.buttons && gone > PULL) take(near)
      else if (near.isMouse ? !event.buttons : gone > SLACK) forget()
    }
  })
  // That a finger or a mouse has gone is heard before what stands on the wall
  // hears it, and may stop it: nothing is held with no finger.
  useEventListener(window, 'pointerup', ({ pointerId }: PointerEvent) => {
    if (near?.pointer === pointerId) forget()
    if (lifter !== pointerId) return
    lifter = null
    swallowPress()
    void letGo(drop)
  }, { capture: true })
  useEventListener(window, 'pointercancel', ({ pointerId }: PointerEvent) => {
    if (near?.pointer === pointerId) forget()
    if (lifter !== pointerId) return
    lifter = null
    void letGo(putBack)
  }, { capture: true })
  useEventListener(window, 'keydown', (event: KeyboardEvent) => {
    if (!hand || event.key !== 'Escape') return
    event.stopPropagation()
    void letGo(putBack)
  }, { capture: true })
  // One that cannot be cancelled is of a scroll already begun, which ends the
  // touch for the page in a moment.
  useEventListener(wall, 'touchmove', (event: TouchEvent) => hand && event.cancelable && event.preventDefault(), { passive: false })
  // What a browser makes of a long press, or of a mouse that pulls a link or
  // a picture, while a thing is about to be lifted, or is: a menu, or a drag
  // of its own.
  useEventListener(wall, 'contextmenu', (event: Event) => (hand || (near && !near.isMouse)) && event.preventDefault())
  useEventListener(wall, 'dragstart', (event: Event) => (hand || near) && event.preventDefault())
  // A wall that leaves the page with a thing in the hand never lets it go.
  onScopeDispose(() => hand?.free())
  return { putBack: () => void letGo(putBack) }
}
