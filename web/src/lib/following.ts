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
// it, or those above it are drawn anew. It is known by the first message that
// begins in view, between the App's top and its foot, or, where none does, by
// the one that fills it: by how far into the content it stood, and stands. A
// message carries data-place, its name, which it keeps where it is drawn again
// by another element, as an earlier session's is. A note's data-place is empty,
// since it may go as its session ends: it is known by its element alone, and only
// where there is no message. A day's heading carries none, since it moves when what
// is added holds more of its day.
//
// Where the messages leave the page before they are drawn anew, a browser that
// lays the empty page out meanwhile has the view at its top, which is its end
// too, and one that does not leaves it where it was. So a view that does not
// follow is not read until they are back, and is put back by what was read,
// whichever it was: then, where it is shown, or else once it is. Messages drawn
// anew may be less high, so that the end has come up to the user with them: a
// view put back at its end follows it from there, whichever it was too.
//
// What has arrived below such a user is counted in one place, whatever has the
// sizes read (measure()): by how much higher the content is from the start of
// the last message there was, wherever that is drawn by then. So nothing that
// befalls what is above it is taken for an arrival, nor hides one that comes
// with it, as where a session has ended and the next one's messages are there
// by the same answer.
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

// A box's padding, over what it holds and under it: the view's are the App's top
// and its foot, which it passes under.
function paddingOf(box: HTMLElement) {
  const { paddingTop, paddingBottom } = getComputedStyle(box)
  return { over: parseFloat(paddingTop) || 0, under: parseFloat(paddingBottom) || 0 }
}
// The height a box has for what it holds, within its padding, as its
// observer reads it: of the view, what it shows between the App's top and its
// foot.
function roomOf(box: HTMLElement): number {
  const { over, under } = paddingOf(box)
  return box.clientHeight - over - under
}

// The messages and the notes in a box, the scroller or its content, in order.
const placesIn = (box: HTMLElement) => [...box.querySelectorAll<HTMLElement>('[data-place]')]

// How far into what a box holds a part of it stands, from below the padding over
// that: what lies under the App's top is of another height in another view.
const depthOf = (part: Element, box: HTMLElement) => part.getBoundingClientRect().top - box.getBoundingClientRect().top - paddingOf(box).over + box.scrollTop

// A message or note that was on the page: by its element, its name, and how
// far it stood into what a box holds.
interface Known {
  message: HTMLElement
  name: string
  depth: number
}
const knownIn = (box: HTMLElement, message: HTMLElement | undefined): Known | null =>
  message ? { message, name: message.dataset.place!, depth: depthOf(message, box) } : null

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
  // The view's width and its room, and its content's, as they were last read,
  // and the last message that was there then.
  let sizes = { width: 0, room: 0, content: 0 }
  let last: Known | null = null
  // Where a view that does not follow stood on the last frame, and the next
  // frame it is looked at on.
  let stood = 0
  let looking = 0
  // What was read in a view that does not follow as it last stood still, or
  // just before it was drawn anew. This alone says what that was, and with
  // `stood` where, for as long as the view cannot be read: while it is away,
  // hidden since and not yet put back, and while it is redrawing.
  let reading: Known | null = null
  let away = false
  // Whether what such a view shows is being drawn anew: from just before it is
  // until it is there, or until the App has moved the view elsewhere. And
  // whether the view was shown for any of that since it was read, over a page
  // with less in it, where the browser may have moved it.
  let redrawing = false
  let shifted = false
  // Whether that was over while the view was hidden, which is yet to be read: the
  // end may have come up to the user with it, as is seen once the view is shown.
  let redrawn = false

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
    if (!element || following.value || away || redrawing || hidden(element)) return
    if (element.scrollTop === stood) {
      end = endOf(element)
      mark(element)
    } else {
      stood = element.scrollTop
      looking = requestAnimationFrame(look)
    }
  }
  function mark(element: HTMLElement) {
    stood = element.scrollTop
    shifted = false
    const { top, bottom } = element.getBoundingClientRect()
    const { over, under } = paddingOf(element)
    const [edge, foot] = [top + over, bottom - under]
    const below = placesIn(element).filter((each) => each.getBoundingClientRect().bottom > edge)
    const messages = below.filter((each) => each.dataset.place)
    const known = messages.length ? messages : below
    reading = knownIn(element, known.find((each) => {
      const begins = each.getBoundingClientRect().top
      return begins >= edge && begins < foot
    }) ?? known[0])
  }
  // Where one is drawn now: by its name, since its element may have gone, or be
  // another message's by now; and by that where it has no name, or has another
  // since, as a message just sent once it is recorded. Null for what has left
  // the page.
  function drawnNow({ message, name }: Known, box: HTMLElement): HTMLElement | null {
    const isOf = (each: HTMLElement) => each.dataset.place === name
    const named = name === '' || (message.isConnected && isOf(message)) ? undefined : placesIn(box).find(isOf)
    return named ?? (message.isConnected ? message : null)
  }
  // How much further into what the box holds one stands than it did, and where
  // it stands from now on; or null where it has left the page, of which nothing
  // is known.
  function sunk(known: Known | null, box: HTMLElement): number | null {
    const message = known && drawnNow(known, box)
    if (!message) return null
    const was = known.depth
    Object.assign(known, { message, depth: depthOf(message, box) })
    return known.depth - was
  }
  // Puts the view, `from` where it stood over what was read, where that stands
  // now: over what was added above it, which moved its end too and is not what
  // has arrived below.
  function putBack(element: HTMLElement, from: number) {
    const by = sunk(reading, element) ?? 0
    element.scrollTop = from + by
    stood += by
    end += by
  }
  // Leaves a view that is shown again where it was, or where the user has
  // scrolled it to since it is shown. Where the browser may have moved it, or
  // its end is above where it was, so that the browser has put it there, where
  // it stands is not the user's doing.
  function shownAgain(element: HTMLElement) {
    const isCutShort = element.scrollTop < stood && element.scrollTop >= endOf(element) - ROUNDING
    putBack(element, shifted || isCutShort ? stood : element.scrollTop)
    away = false
  }
  // Reads the sizes, and says whether the view has another one since they
  // were last read, and whether it has opened over the same content; and counts
  // what has arrived below meanwhile. At another width the content is wrapped
  // anew, and what became of either says nothing of the other.
  function measure(element: HTMLElement) {
    const was = sizes
    const held = content.value!
    sizes = { width: element.clientWidth, room: roomOf(element), content: roomOf(held) }
    const wrapped = sizes.width !== was.width
    const by = sunk(last, held)
    arrived ||= !wrapped && sizes.content > was.content + Math.ceil(by ?? 0)
    // One with a name, since a reply that is still arriving has none; and looked
    // for again only where another may be the last, since this is read at every
    // scroll, and a conversation is long.
    if (by === null || sizes.content !== was.content) last = knownIn(held, placesIn(held).findLast((each) => each.dataset.place))
    return { resized: wrapped || sizes.room !== was.room, opened: !wrapped && sizes.room > was.room }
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
      if (redrawing) {
        shifted = true
        return
      }
      if (away) shownAgain(element)
    }
    const { scrollTop } = element
    const now = endOf(element)
    const { resized, opened } = measure(element)
    // At the end as it is, and at that or as it was.
    const atEnd = scrollTop >= now - ROUNDING
    const back = atEnd || scrollTop >= end - ROUNDING
    if (following.value) following.value = back || resized
    else following.value = (byScroll && back && scrollTop > stood) || ((opened || redrawn) && atEnd)
    redrawn = false
    if (following.value) {
      if (!atEnd) element.scrollTop = element.scrollHeight
      end = now
    }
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
    redrawing = false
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
  // It ends once they are there, and a view that is hidden then is put back once
  // it is shown. Says whether what was read has left the page: the view is then
  // left where it is.
  async function addAbove(add: (adding: () => void) => Promise<void>): Promise<boolean> {
    // One that begins while another goes on is a part of that one, which ends it.
    let isFirst = false
    await add(() => {
      const element = scroller.value
      if (!element || redrawing) return
      if (!away && !hidden(element)) mark(element)
      shifted = !hidden(element)
      redrawing = isFirst = true
    })
    await nextTick()
    const element = scroller.value
    if (!element || !isFirst || !redrawing) return false
    redrawing = false
    if (!reading || !drawnNow(reading, element)) return true
    redrawn = hidden(element)
    if (!redrawn) {
      putBack(element, stood)
      placed()
    }
    return false
  }
  useResizeObserver([scroller, content], () => read(false))
  onScopeDispose(() => cancelAnimationFrame(looking))
  return { following: readonly(following), scrolled, changed, placed, toEnd, moveBy, addAbove }
}
