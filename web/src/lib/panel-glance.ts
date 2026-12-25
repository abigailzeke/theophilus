// What a small surface, as a tile, takes of a panel as the dashboard holds it
// (lib/dashboard.ts), so that every one says one thing of it: its glance
// (lib/glance.ts), how many columns it spans, how high it stands, and what a
// screen reader hears.
//
// How many columns a tile spans is acrossOf()'s to say, by its size alone.
// How high a tile stands is heightOf()'s to say, to the tile and to whoever
// stands it among others: in rows of a grid, two of which are a small tile.
// It is worked out from what kind of thing the tile shows and how many, and
// never from how long its words are, so that no tile's words move another.
//
// A panel never read is being read for the first time while no failure is
// known of it, or while it is asked for again; but not where its tool's
// state is news, which is known already. Its glance has
// nothing to say then, and it is heard by its title, and that it is
// loading by `status`. Any other is heard by its `name`, its title and its
// glance's sentence; or, where the surface has its rows heard by themselves,
// by its `short` name, its title and how it stands.
//
// Its first read, and one that was asked for by its own control, is said as
// it goes on; and where that fails, `status` says why, until another is asked
// for or the panel is filled. Any other says nothing.

import { computed, ref, watch } from 'vue'
import type { HeldPanel, PanelSize } from './dashboard'
import { glanceOf, type Glance } from './glance'
import { W, isolated } from './words'

// Two columns for a wide one, and one for any other.
export const acrossOf = (size: PanelSize): number => (size === 'wide' ? 2 : 1)

// One row for a panel with no more to say than that it is there, two for any
// other, and twice as many where it is tall; and, where it is wide and shows
// rows of its own, one for each of those, and one for its head and what
// counts the rest.
export function heightOf({ brief, rows }: Glance, size: PanelSize): number {
  if (size === 'wide' && rows !== null) return rows + 1
  if (size === 'tall') return brief ? 2 : 4
  return brief ? 1 : 2
}

export function usePanelGlance(props: { panel: HeldPanel; now: Date }) {
  const glance = computed(() => glanceOf(props.panel, props.now))
  const isFirstRead = computed(() => {
    const { lead, failure, wasRead } = glance.value
    const isNews = lead.kind === 'status' && lead.tone !== 'good'
    return !wasRead && (failure === null || props.panel.refreshing) && !isNews
  })
  const named = (said: string) => {
    const title = isolated(props.panel.title)
    return isFirstRead.value || said === '' ? title : W.dashboard.spoken.of(title, said)
  }
  const name = computed(() => named(glance.value.sentence))
  const short = computed(() => named(glance.value.standing))
  const missed = ref<string | null>(null)
  watch([() => isFirstRead.value || props.panel.refreshing, () => glance.value.failure], ([isSaid, failure], [wasSaid]) => {
    if (isSaid || failure === null) missed.value = null
    else if (wasSaid) missed.value = failure
  })
  const status = computed(() => {
    if (isFirstRead.value) return W.dashboard.loadingOf(props.panel.title)
    return props.panel.refreshing ? W.dashboard.refreshing : (missed.value ?? '')
  })
  return { glance, isFirstRead, name, short, status }
}
