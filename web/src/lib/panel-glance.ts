// What a small surface, as a tile, takes of a panel as the dashboard holds it
// (lib/dashboard.ts), so that every one says one thing of it: its glance
// (lib/glance.ts), and what a screen reader hears.
//
// A panel never read, or that could not be, is being read for the first
// time while no failure is known of it, or while it is read again; but not
// where its tool's state is news, which is known already. Its glance has
// nothing to say then, and it is heard by its title, and that it is
// loading by `status`. Any other is heard by its title and its glance's
// sentence.
//
// What is held of a panel stays when a later read fails. `kept` is why it
// is not newer, for the surface to say beside it; and null where nothing is
// held, since that why is then itself what leads.
//
// A read of the panel that was asked for, by its own control, is said as it
// goes on; and where it fails, `status` says why, until another is asked for
// or the panel is filled. One that nobody asked for says nothing.

import { computed, ref, watch } from 'vue'
import type { HeldPanel } from './dashboard'
import { glanceOf } from './glance'
import { W, isolated } from './words'

export function usePanelGlance(props: { panel: HeldPanel; now: Date }) {
  const glance = computed(() => glanceOf(props.panel, props.now))
  const isFirstRead = computed(() => {
    const { at, failure, refreshing } = props.panel
    const { lead } = glance.value
    const isNews = lead.kind === 'status' && lead.tone !== 'good'
    return at === null && (failure === null || refreshing) && !isNews
  })
  const kept = computed(() => (isFirstRead.value || glance.value.lead.kind === 'nothing' ? null : glance.value.failure))
  const name = computed(() => {
    const title = isolated(props.panel.title)
    return isFirstRead.value ? title : W.dashboard.spoken.of(title, glance.value.sentence)
  })
  const missed = ref<string | null>(null)
  watch([() => props.panel.refreshing, () => props.panel.failure], ([isAsked, failure], [wasAsked]) => {
    if (isAsked || failure === null) missed.value = null
    else if (wasAsked) missed.value = glance.value.failure
  })
  const status = computed(() => {
    if (isFirstRead.value) return W.dashboard.loadingOf(props.panel.title)
    return props.panel.refreshing ? W.dashboard.refreshing : (missed.value ?? '')
  })
  return { glance, isFirstRead, kept, name, status }
}
