import { expect } from '@playwright/test'
import { readFile } from 'node:fs/promises'
import { sha256 } from '../shared/examples.js'

export const isUpload = (response) =>
  new URL(response.url()).pathname === '/api/runs' && response.request().method() === 'POST'

export class WorkbenchPage {
  constructor(page) {
    this.page = page
    this.form = page.locator('#import-dialog')
    this.metric = page.locator('#metric')
    this.epoch = page.locator('#epoch')
    this.chart = page.locator('#chart')
    this.warning = page.locator('#compare-warning')
    this.source = page.locator('#source-dialog')
    this.confirmation = page.locator('#delete-dialog')
  }

  reading(run) {
    return this.page.locator(`[data-source-id="${run.id}"]`)
  }

  async listRuns() {
    const response = await this.page.request.get('/api/runs')
    expect(response.ok()).toBe(true)
    return response.json()
  }

  async upload(name, file, fields = {}) {
    await this.page.locator('#open-import').click()
    await this.form.locator('[name=file]').setInputFiles(file)
    for (const [key, value] of Object.entries({ name, ...fields })) {
      await this.form.locator(`[name=${key}]`).fill(value)
    }
    const pending = this.page.waitForResponse(isUpload)
    await this.form.locator('#submit-import').click()
    return pending
  }

  async importRun(name, file, fields) {
    const bytes = typeof file === 'string' ? await readFile(file) : file.buffer
    const response = await this.upload(name, file, fields)
    expect(response.status()).toBe(201)
    const { id, sha256: hash } = await response.json()
    expect(hash).toBe(sha256(bytes))
    await expect(this.form).toBeHidden()
    await expect(this.page.locator(`[data-run-id="${id}"]`)).toBeChecked()
    return { id, name, hash, lines: bytes.toString('utf8').trimEnd().split(/\r?\n/) }
  }

  async selectEpoch(epoch) {
    await this.epoch.fill(String(epoch))
    await this.epoch.press('Enter')
    await expect(this.epoch).toHaveValue(String(epoch))
  }

  async download() {
    const pending = this.page.waitForEvent('download')
    await this.page.locator('#export').click()
    return readFile(await (await pending).path())
  }

  async requestDeletion(run) {
    await this.page.locator(`[data-remove-id="${run.id}"]`).click()
    await expect(this.confirmation).toBeVisible()
    await expect(this.confirmation).toContainText(run.name)
  }

  async removeRun(run) {
    await this.requestDeletion(run)
    await this.page.locator('#confirm-delete').click()
    await expect(this.page.locator(`[data-run-id="${run.id}"]`)).toHaveCount(0)
  }
}
