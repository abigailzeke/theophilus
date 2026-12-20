// The kit page, for developers and never shipped with the App: every page
// in pages/, in the order of their file names, on the App's own theme.
import { type Component, createApp, h } from 'vue'
import { icons } from '@/lib/icons'
import './kit.css'

const pages = import.meta.glob<Component>('./pages/*.vue', { eager: true, import: 'default' })

// Each page in a section of its own, by its name: kit-page-controls.
const named = (file: string) => file.replace(/^\.\/pages\/(.*)\.vue$/, '$1')

createApp({
  render: () => Object.keys(pages).sort().map((file) => h('section', { id: `kit-page-${named(file)}` }, [h(pages[file])])),
}).use(icons).mount('#kit')
