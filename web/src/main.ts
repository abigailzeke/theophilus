import { createApp } from 'vue'
import App from './App.vue'
import { followAppearance } from './lib/appearance'
import { icons } from './lib/icons'
import './theme.css'

// public/appearance.js applied the stored appearance before the first
// paint. followAppearance() applies choices made in another tab of the
// App.
followAppearance()

createApp(App).use(icons).mount('#app')
