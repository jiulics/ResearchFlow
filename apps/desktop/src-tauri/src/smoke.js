;(() => {
  if (window !== window.top) return
  const ready = setInterval(() => {
    const samples = document.querySelector('#load-samples:not(:disabled)')
    if (!samples) return
    clearInterval(ready)
    samples.click()
    const values = setInterval(() => {
      const cards = Array.from(document.querySelectorAll('[data-source-id]'))
      if (!['0.7030', '0.5916'].every((v) => cards.some((c) => c.innerText.includes(v)))) return
      clearInterval(values)
      cards[0].click()
      const source = setInterval(() => {
        const line = document.querySelector('#source-line')?.textContent
        const hash = document.querySelector('#source-hash')?.textContent
        if (!line?.includes('75') || !/[0-9a-f]{64}/i.test(hash)) return
        clearInterval(source)
        document.title = 'ResearchFlow smoke passed'
      }, 100)
    }, 100)
  }, 100)
})()
