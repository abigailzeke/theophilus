// The API client and the store shared by the App's components, and the
// log's store, which keeps its filters while the App is open.

import { createApi, createLogApi } from './lib/api'
import { createLogStore } from './lib/log'
import { createStore, newMessageId } from './lib/store'

export const api = createApi((input, init) => fetch(input, init))

export const store = createStore({
  api,
  newId: newMessageId,
  wait: (milliseconds) => new Promise((resolve) => setTimeout(resolve, milliseconds)),
  now: () => performance.now(),
})

export const logStore = createLogStore({ api: createLogApi((input, init) => fetch(input, init)) })
