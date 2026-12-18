// The only script on the page: the Copy buttons. Each copies the address
// shown above it, read from the page itself, so what is copied is always
// what the donor sees. The page works without it.
const toast = document.getElementById('toast')
let toastTimer = null

function say (text) {
  toast.textContent = text
  toast.classList.add('shown')
  clearTimeout(toastTimer)
  toastTimer = setTimeout(() => toast.classList.remove('shown'), 2500)
}

// Selects the address, so it can be copied by hand when the browser does
// not let the page copy it.
function select (element) {
  const range = document.createRange()
  range.selectNodeContents(element)
  const selection = window.getSelection()
  selection.removeAllRanges()
  selection.addRange(range)
}

for (const button of document.querySelectorAll('button[data-copy]')) {
  const address = document.getElementById(button.dataset.copy)
  if (!address) continue
  button.hidden = false
  button.addEventListener('click', async () => {
    const text = address.textContent.trim()
    try {
      await navigator.clipboard.writeText(text)
      say('Address copied. Check it after you paste it.')
    } catch {
      select(address)
      say('Address selected. Copy it with your keyboard.')
    }
  })
}
