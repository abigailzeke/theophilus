// Direction A draws every icon at a stroke of 1.75, where Lucide draws 2.
// It is given here once, to every icon of Lucide's in an app that uses
// this plugin: the App, and the kit's page. An icon drawn at another stroke
// says so where it is drawn.
import { LUCIDE_CONTEXT } from '@lucide/vue'
import type { Plugin } from 'vue'

export const A_STROKE = 1.75

export const icons: Plugin = {
  install: (app) => app.provide(LUCIDE_CONTEXT, { strokeWidth: A_STROKE }),
}
