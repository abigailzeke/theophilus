// The appearance chosen on this device, applied before the first paint: a
// classic script, loaded and run from the page's head before its
// stylesheet, so that no screen is ever drawn in the other theme. It is a
// file of its own, since the page's policy runs no inline script. It
// applies the choice as src/lib/appearance.ts does, which a unit test holds
// it to; with no choice kept, or none readable, it changes nothing, and the
// stylesheet follows the system.
;(function () {
  var choice = null
  try {
    choice = window.localStorage.getItem('theophilus.appearance')
  } catch (refused) {
    return
  }
  if (choice !== 'light' && choice !== 'dark') return
  document.documentElement.setAttribute('data-theme', choice)
  var scheme = document.querySelector('meta[name="color-scheme"]')
  if (scheme) {
    if (!scheme.hasAttribute('data-system')) scheme.setAttribute('data-system', scheme.getAttribute('content') || '')
    scheme.setAttribute('content', choice)
  }
  var metas = document.querySelectorAll('meta[name="theme-color"]')
  for (var index = 0; index < metas.length; index += 1) {
    var meta = metas[index]
    if (!meta.hasAttribute('data-media')) meta.setAttribute('data-media', meta.getAttribute('media') || '')
    meta.setAttribute('media', meta.getAttribute('data-media').indexOf(choice) !== -1 ? 'all' : 'not all')
  }
})()
