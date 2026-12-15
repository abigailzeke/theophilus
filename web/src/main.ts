import { createApp } from 'vue'
import App from './App.vue'
import { followAppearance } from './lib/appearance'
import './styles.css'

// public/appearance.js applied the stored appearance before the first
// paint. followAppearance() applies choices made in another tab of the
// App.
followAppearance()

createApp(App).mount('#app')
