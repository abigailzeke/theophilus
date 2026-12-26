// Whether the conversation follows its end, for the conversation's scroller,
// and the one place where it is decided.
//
// The conversation follows its end while the view stands at it. Whenever the
// end may have moved, as a reply arrives or the view resizes, the view is
// read where it then stands, against the end as it was before, and is taken
// to the new end only from there. So a user who has scrolled up stays where
// they are, by however little and by whatever means they scrolled, also when
// the browser has yet to say that they did.
//
// The browser moves a view that resizes too, and may say that it was
// scrolled before it says that it has another size: as a phone is turned the
// view is laid out at one size and then at another, and is left where the
// end was for that moment. So where a view that follows has another width or
// another height than when it was last read, its place is not the user's
// doing, and it is taken along from any.
//
// The user is taken along again once they have scrolled back down to the
// end: the one there was when they set out for it, since a reply moves the
// end on while a scroll is on its way, and a key's or a wheel's stops where
// the end had been. They are, too, once the view has opened down to its end,
// as when a phone's keyboard falls, since all they were reading is still in
// it. An end that comes up to them, as content under them goes or is wrapped
// anew, is not one they went back to.
//
// What the user reads stays where it stands as older messages are added above
// it, or those above it are drawn anew. It is known by the first message or
// note that begins in view, below the App's top, or, where none does, by the
// one that fills it; each carries data-place, and a day's heading none, since
// that moves when what is added holds more of its day: by how far into the
// content it stood, and stands. A message's data-place is its name, which it
// keeps where it is drawn again by another element, as an earlier session's is;
// a note has none, and is known by its element alone.
//
// A view that is hidden, as behind another of the App's, stands nowhere and
// has no end. One that does not follow is not read while it is, so that it is
// shown again as it was left: what was added above it meanwhile is made up for
// then, by the message that was in view as it was last read. One that follows
// is taken along once it is shown, as from any other size.
import { useResizeObserver } from '@vueuse/core'
import { nextTick, onScopeDispose, readonly, ref, type Ref } from 'vue'

// How far from the end the view may stand and be at it, in points: a browser
// gives its place in fractions of one, and its heights in whole ones.
const ROUNDING = 1

const endOf = (scroller: HTMLElement) => scroller.scrollHeight - scroller.clientHeight
const hidden = (scroller: HTMLElement) => scroller.clientHeight === 0

// A box's padding, over what it holds and under it: the view's over it is the
// App's top, which it passes under.
function paddingOf(box: HTMLElement) {
  const { paddingTop, paddingBottom } = getComputedStyle(box)
  return { over: parseFloat(paddingTop) || 0, under: parseFloat(paddingBottom) || 0 }
}
// The height a box has for what it holds, within its padding, as its
// observer reads it: of the view, what it shows below the App's top.
function roomOf(box: HTMLElement): number {
  const { over, under } = paddingOf(box)
  return box.clientHeight - over - under
}

// The messages and the notes in the scroller, in order.
const placesIn = (scroller: HTMLElement) => [...scroller.querySelectorAll<HTMLElement>('[data-place]')]

// How far into what the scroller holds a part of it stands.
const depthOf = (part: Element, scroller: HTMLElement) => part.getBoundingClientRect().top - scroller.getBoundingClientRect().top + scroller.scrollTop

// For a scroller and the `content` in it. `following` says whether the view
// follows, to be read alone. `told` hears it whenever that or the end may
// have changed, and with it whether anything has arrived below since the
// view left its end. scrolled() is for a scroll of the user's, and changed()
// for a change of the content, once it is on the page; a change of either's
// size is seen here. The App adds what is above what is read by addAbove(),
// and moves the view by toEnd(), from wherever it stands, and by moveBy(), and
// says placed() where it has moved it otherwise: it then follows if it was put
// at the end.
export function useFollowing(scroller: Ref<HTMLElement | null>, content: Ref<HTMLElement | null>, told: (following: boolean, arrived: boolean) => void) {
  const following = ref(true)
  let arrived = false
  // The end the view is read against: as it was when the view last followed
  // it, or last stood still.
  let end = 0
  // The view's width and its room, and its content's, as they were last read.
  let sizes = { width: 0, room: 0, content: 0 }
  // Where a view that does not follow stood on the last frame, and the next
  // frame it is looked at on.
  let stood = 0
  let looking = 0
  // The message or note that was read in a view that does not follow as it
  // last stood still, and how far into the content it stood; and whether the
  // view has been hidden since.
  let reading: { message: HTMLElement; name: string; depth: number } | null = null
  let away = false

  function tell() {
    arrived &&= !following.value
    told(following.value, arrived)
    if (!following.value) looking ||= requestAnimationFrame(look)
  }
  // Frame by frame, until the view stands where it stood on the frame before.
  // One that is shown again is first put where it was, by read().
  function look() {
    looking = 0
    const element = scroller.value
    if (!element || following.value || away || hidden(element)) return
    if (element.scrollTop === stood) {
      end = endOf(element)
      mark(element)
    } else {
      stood = element.scrollTop
      looking = requestAnimationFrame(look)
    }
  }
  function mark(element: HTMLElement) {
    const { top, bottom } = element.getBoundingClientRect()
    const edge = top + paddingOf(element).over
    const inView = placesIn(element).filter((each) => each.getBoundingClientRect().bottom > edge)
    const message = inView.find((each) => {
      const begins = each.getBoundingClientRect().top
      return begins >= edge && begins < bottom
    }) ?? inView[0]
    reading = message ? { message, name: message.dataset.place!, depth: depthOf(message, element) } : null
  }
  // What was read, where it is drawn now: by its name, since its element may
  // have gone, or be another message's by now; and by that where it has no name,
  // or has another since, as a message just sent once it is recorded. Null for
  // what has left the page.
  function readIn(element: HTMLElement): HTMLElement | null {
    if (!reading) return null
    const { message, name } = reading
    const isOf = (each: HTMLElement) => each.dataset.place === name
    const named = name === '' || (message.isConnected && isOf(message)) ? undefined : placesIn(element).find(isOf)
    return named ?? (message.isConnected ? message : null)
  }
  // How much further into the content what is read stands than it did, and
  // where it stands from now on; or null where it has left the page, of which
  // nothing is known.
  function sunk(element: HTMLElement): number | null {
    const message = readIn(element)
    if (!reading || !message) return null
    const was = reading.depth
    reading = { ...reading, message, depth: depthOf(message, element) }
    return reading.depth - was
  }
  // Leaves a view that is shown again where it was, over what was added above
  // it while it was hidden, which moved its end too and is not what has
  // arrived below. Where that end is above where the view was, the browser has
  // put it there, and not the user.
  function shownAgain(element: HTMLElement) {
    away = false
    const by = sunk(element) ?? 0
    const isCutShort = element.scrollTop < stood && element.scrollTop >= endOf(element) - ROUNDING
    element.scrollTop = (isCutShort ? stood : element.scrollTop) + by
    stood += by
    end += by
    sizes.content += Math.ceil(by)
  }
  // Reads the sizes, and says whether the view has another one since they
  // were last read, whether it has opened over the same content, and whether
  // that has grown. At another width the content is wrapped anew, and what
  // became of either says nothing of the other.
  function measure(element: HTMLElement) {
    const was = sizes
    sizes = { width: element.clientWidth, room: roomOf(element), content: content.value ? roomOf(content.value) : 0 }
    const wrapped = sizes.width !== was.width
    return { resized: wrapped || sizes.room !== was.room, opened: !wrapped && sizes.room > was.room, grown: !wrapped && sizes.content > was.content }
  }
  // Reads the view where it stands. Only a scroll of the user's takes them
  // back to the end: a travel of the App's passes where the end had been, and
  // goes on to where it is.
  function read(byScroll: boolean) {
    const element = scroller.value
    if (!element) return
    if (!following.value) {
      if (hidden(element)) {
        away = true
        return
      }
      if (away) shownAgain(element)
    }
    const { scrollTop } = element
    const now = endOf(element)
    const { resized, opened, grown } = measure(element)
    // At the end as it is, and at that or as it was.
    const atEnd = scrollTop >= now - ROUNDING
    const back = atEnd || scrollTop >= end - ROUNDING
    if (following.value) following.value = back || resized
    else following.value = (byScroll && back && scrollTop > stood) || (opened && atEnd)
    if (following.value) {
      if (!atEnd) element.scrollTop = element.scrollHeight
      end = now
    }
    arrived ||= grown
    tell()
  }
  const scrolled = () => read(true)
  // A view that follows is taken along at once, so that nothing finds it
  // short of its end before the next frame. One that does not is not read
  // now: it could be laid out between two of the App's renders, whose
  // clamping would move it.
  function changed() {
    if (following.value) read(false)
    else tell()
  }
  function placed() {
    const element = scroller.value
    if (!element) return
    away = false
    measure(element)
    end = endOf(element)
    following.value = element.scrollTop >= end - ROUNDING
    tell()
  }
  function toEnd() {
    if (scroller.value) scroller.value.scrollTop = scroller.value.scrollHeight
    placed()
  }
  function moveBy(distance: number) {
    if (scroller.value) scroller.value.scrollTop += distance
    placed()
  }
  // `add` puts older messages in, or has those above drawn anew, and calls what
  // it is given just before it does, which is when a view that is shown is read:
  // not as they were asked for, so that a message sent meanwhile stays in view.
  // Where what was read has left the page, the view is left where it is.
  async function addAbove(add: (adding: () => void) => Promise<void>) {
    // Where the view stood as it was read, since a browser moves one whose
    // content is less high than before up to its end by itself.
    let was: number | null = null
    await add(() => {
      if (!scroller.value) return
      was = scroller.value.scrollTop
      if (!hidden(scroller.value)) mark(scroller.value)
    })
    await nextTick()
    const element = scroller.value
    if (was === null || !element || hidden(element)) return
    const by = sunk(element)
    if (by !== null) moveBy(was + by - element.scrollTop)
  }
  useResizeObserver([scroller, content], () => read(false))
  onScopeDispose(() => cancelAnimationFrame(looking))
  return { following: readonly(following), scrolled, changed, placed, toEnd, moveBy, addAbove }
}
