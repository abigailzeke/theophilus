// The device's clock, for the components that show something by it: one
// time for all of them, read again every 30 seconds by one interval, which
// starts with its first reader and stops with its last.

import { computed, onScopeDispose, ref, type ComputedRef } from 'vue'

const EVERY = 30000

const now = ref(new Date())
let readers = 0
let ticking = 0

// Called in a component's setup: the time now, as every reader has it.
export function useNow(): ComputedRef<Date> {
  if (readers === 0) {
    now.value = new Date()
    ticking = window.setInterval(() => {
      now.value = new Date()
    }, EVERY)
  }
  readers += 1
  onScopeDispose(() => {
    readers -= 1
    if (readers === 0) {
      window.clearInterval(ticking)
      ticking = 0
    }
  })
  return computed(() => now.value)
}
