// A stand-in for the browser's modal dialogs, which jsdom has not: one opens
// by showModal(), and closes by close(), which says so a task later, as a
// browser does. It holds no focus and gives none back. It counts how often
// any is opened and closed, and stands until end() is called.

export function modalDialogs() {
  const { showModal, close } = HTMLDialogElement.prototype
  const calls = {
    opened: 0,
    closed: 0,
    end: () => void Object.assign(HTMLDialogElement.prototype, { showModal, close }),
  }
  HTMLDialogElement.prototype.showModal = function (this: HTMLDialogElement) {
    calls.opened += 1
    this.setAttribute('open', '')
  }
  HTMLDialogElement.prototype.close = function (this: HTMLDialogElement) {
    if (!this.open) return
    calls.closed += 1
    this.removeAttribute('open')
    setTimeout(() => this.dispatchEvent(new Event('close')))
  }
  return calls
}
