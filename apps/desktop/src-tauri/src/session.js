;(() => {
  const origin = 'http://127.0.0.1:__PORT__'
  if (window !== window.top || location.origin !== origin) return
  const send = window.fetch.bind(window)
  window.fetch = (input, init) => {
    const url = new URL(input instanceof Request ? input.url : input, document.baseURI)
    if (url.origin !== origin || !url.pathname.startsWith('/api/')) return send(input, init)
    const request = new Request(input, init)
    const headers = new Headers(request.headers)
    headers.set('X-ResearchFlow-Session', '__TOKEN__')
    return send(request, { headers, redirect: 'error' })
  }
})()
