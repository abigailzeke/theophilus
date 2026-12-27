// The App's one dashboard (lib/dashboard.ts), which every reader of it takes
// from here: the number on the message box's button, the dashboard's view and
// a panel opened in it. None of them asks the server by itself.
//
// It is held here from when the App is ready for as long as it stays so,
// whatever view is shown, and read again at each notice of something that a
// panel shows (lib/live.ts), and by nothing else while no view of it is open:
// each such read costs no model call and no run of a tool. Nothing of it is
// shown here, so nothing is said by it of what was not kept. A view of it opens
// it besides, which has it read afresh, says that, and lets go of what it said
// as it closes.
//
// It is a file of its own, beside app.ts and not in it, so that no code that
// a panel is drawn from has the store's own names in it
// (tests/unit/dashboard-names.test.ts).
import { watch } from 'vue'
import { api, store } from './app'
import { createDashboard } from './lib/dashboard'

export const dashboard = createDashboard(api.dashboard, api.changePanel, api.arrangePanels)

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
