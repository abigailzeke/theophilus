// The App's one dashboard (lib/dashboard.ts), which every reader of it takes
// from here: the number on the message box's button, the dashboard's view and
// a panel opened in it. None of them asks the server by itself.
//
// It is held here from when the App is ready for as long as it stays so,
// whatever view is shown, and read again at each notice of something that a
// panel shows (lib/live.ts), and, where that read fails, by the tries of the
// dashboard's own and as the stream of notices opens; and by nothing else while
// no view of it is open: each such read costs no model call and no run of a
// tool. Nothing of it is shown here, so nothing is said by it of what was not
// kept. A view of it opens it besides, which has it read afresh, says that, and
// lets go of what it said as it closes.
//
// Its clock is given it here, since it knows nothing of the page: what comes due
// while the page is hidden waits until it is shown, as every other read does.
//
// It is a file of its own, beside app.ts and not in it, so that no code that
// a panel is drawn from has the store's own names in it
// (tests/unit/dashboard-names.test.ts).
import { watch } from 'vue'
import { api, store } from './app'
import { createDashboard } from './lib/dashboard'
import type { Later } from './lib/waits'

const later: Later = (milliseconds, call) => {
  const timer = setTimeout(() => {
    if (document.visibilityState === 'hidden') document.addEventListener('visibilitychange', call, { once: true })
    else call()
  }, milliseconds)
  return () => {
    clearTimeout(timer)
    document.removeEventListener('visibilitychange', call)
  }
}

export const dashboard = createDashboard(api.dashboard, api.changePanel, api.arrangePanels, later)

let letGo = () => {}
watch(
  () => store.state.phase === 'ready',
  (isReady) => {
    letGo()
    letGo = isReady ? dashboard.hold() : () => {}
  },
  { immediate: true },
)
watch(() => store.state.dashboardNoticed, () => dashboard.refresh())
watch(() => store.state.noticesOpened, () => dashboard.reached())
