import type { InjectionKey } from 'vue'

export { default as Glass } from './Glass.vue'
export { default as GlassPane } from './GlassPane.vue'

// Given by a Glass to each Button in it: the glass is the button's ground,
// and the button draws itself as the kit's glass variant, whatever its
// caller asks.
export const GLASS: InjectionKey<true> = Symbol('glass')
