// The kit page, for developers and never shipped with the App: every page
// in pages/, in the order of their file names, on the App's own theme.
import { type Component, createApp, h } from 'vue'
import './kit.css'

const pages = import.meta.glob<Component>('./pages/*.vue', { eager: true, import: 'default' })

createApp({ render: () => Object.keys(pages).sort().map((name) => h(pages[name])) }).mount('#kit')
