import assert from 'node:assert/strict'
import { setTimeout as wait } from 'node:timers/promises'

export async function until(read, message) {
  const deadline = Date.now() + 20_000
  while (Date.now() < deadline) {
    const result = await read()
    if (result) return result
    await wait(120)
  }
  throw new Error(message)
}

// Extension action popups are separate Chromium targets, not ordinary Playwright tabs.
function popupSession(browser, sessionId) {
  let serial = 0
  return function send(method, params = {}) {
    const id = ++serial
    const message = JSON.stringify({ id, method, params })
    return new Promise((resolve, reject) => {
      function stop() {
        browser.off('Target.receivedMessageFromTarget', receive)
        clearTimeout(timer)
      }
      const timer = setTimeout(() => {
        stop()
        reject(new Error('Extension popup did not respond to ' + method))
      }, 25_000)
      function receive(event) {
        if (event.sessionId !== sessionId) return
        const result = JSON.parse(event.message)
        if (result.id !== id) return
        stop()
        if (result.error) reject(new Error(result.error.message))
        else resolve(result.result)
      }
      browser.on('Target.receivedMessageFromTarget', receive)
      browser.send('Target.sendMessageToTarget', { sessionId, message }).catch((error) => {
        stop()
        reject(error)
      })
    })
  }
}

export async function openPopup(browser, id, url) {
  const tabs = await browser.send('Target.getTargets', { filter: [{ type: 'tab' }] })
  const tab = tabs.targetInfos.find((entry) => entry.url === url)
  assert.ok(tab, 'Synthetic web page is not open')
  await browser.send('Extensions.triggerAction', { id, targetId: tab.targetId })
  const target = await until(async () => {
    const { targetInfos } = await browser.send('Target.getTargets', { filter: [{}] })
    return targetInfos.find(
      (entry) => entry.type === 'page' && entry.url === `chrome-extension://${id}/popup.html`,
    )
  }, 'The extension action did not open its popup')
  const { sessionId } = await browser.send('Target.attachToTarget', {
    targetId: target.targetId,
    flatten: false,
  })
  const send = popupSession(browser, sessionId)
  await send('Runtime.runIfWaitingForDebugger')
  async function evaluate(expression) {
    const result = await send('Runtime.evaluate', {
      expression,
      returnByValue: true,
      awaitPromise: true,
    })
    if (result.exceptionDetails)
      throw new Error(
        result.exceptionDetails.exception?.description || result.exceptionDetails.text,
      )
    return result.result.value
  }
  await until(
    () => evaluate("document.querySelector('button')?.disabled === false"),
    'The review form was not ready',
  )
  return evaluate
}
