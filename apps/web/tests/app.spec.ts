import { mountSuspended } from '@nuxt/test-utils/runtime'
import { flushPromises } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from '../app/app.vue'

afterEach(() => {
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

describe('RepoLens landing page', () => {
  it('renders the product introduction and repository form', async () => {
    const wrapper = await mountSuspended(App)

    expect(wrapper.get('h1').text()).toContain('Get to know any codebase')
    expect(wrapper.get('label[for="repository-url"]').text()).toContain('public GitHub repository')
    expect(wrapper.get('main').exists()).toBe(true)
    expect(wrapper.text()).not.toContain('Get started')
  })

  it('shows inline validation for an empty submission', async () => {
    const wrapper = await mountSuspended(App)

    await wrapper.get('form').trigger('submit')

    expect(wrapper.get('[role="alert"]').text()).toContain('Enter a GitHub repository URL')
    expect(wrapper.get('input').attributes('aria-invalid')).toBe('true')
  })

  it('rejects malformed or non-canonical GitHub URLs and preserves the value', async () => {
    const wrapper = await mountSuspended(App)
    const input = wrapper.get('input')
    const invalidUrl = 'http://github.com/acme/widget?tab=readme'

    await input.setValue(invalidUrl)
    await wrapper.get('form').trigger('submit')

    expect(wrapper.get('[role="alert"]').text()).toContain('valid HTTPS GitHub URL')
    expect(input.element.value).toBe(invalidUrl)
  })

  it('submits a valid repository URL with an idempotency key and reports the queued job', async () => {
    vi.spyOn(crypto, 'randomUUID').mockReturnValue('request-1')
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({
      repository_id: 'repository-1',
      job_id: 'job-1',
      status: 'queued'
    }), { status: 202 }))
    vi.stubGlobal('fetch', fetchMock)
    const wrapper = await mountSuspended(App)
    const input = wrapper.get('input')

    await input.setValue('https://github.com/Acme/widget')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(fetchMock).toHaveBeenCalledWith('http://localhost:8000/api/v1/repositories', expect.objectContaining({
      method: 'POST',
      headers: expect.objectContaining({ 'Idempotency-Key': 'request-1' }),
      body: JSON.stringify({ github_url: 'https://github.com/Acme/widget' })
    }))
    expect(wrapper.get('form [role="status"]').text()).toContain('accepted and queued')
    expect(wrapper.get('form [role="status"]').text()).toContain('job-1')
    expect(input.element.value).toBe('https://github.com/Acme/widget')
  })

  it('shows API errors instead of reporting successful submission', async () => {
    vi.spyOn(crypto, 'randomUUID').mockReturnValue('request-1')
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({
      detail: { code: 'ingestion_already_active', message: 'An ingestion for this repository is already active.' }
    }), { status: 409 })))
    const wrapper = await mountSuspended(App)

    await wrapper.get('input').setValue('https://github.com/Acme/widget')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(wrapper.get('form [role="alert"]').text()).toContain('already active')
    expect(wrapper.find('form [role="status"]').exists()).toBe(false)
  })

  it('reuses the idempotency key when retrying the same URL after a network error', async () => {
    vi.spyOn(crypto, 'randomUUID').mockReturnValue('request-1')
    const fetchMock = vi.fn()
      .mockRejectedValueOnce(new TypeError('Network unavailable'))
      .mockResolvedValueOnce(new Response(JSON.stringify({
        repository_id: 'repository-1',
        job_id: 'job-1',
        status: 'queued'
      }), { status: 202 }))
    vi.stubGlobal('fetch', fetchMock)
    const wrapper = await mountSuspended(App)

    await wrapper.get('input').setValue('https://github.com/Acme/widget')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(wrapper.get('form [role="alert"]').text()).toContain('Could not reach the RepoLens API')

    await wrapper.get('form').trigger('submit')
    await flushPromises()

    const requestWithIdempotencyKey = expect.objectContaining({
      headers: expect.objectContaining({ 'Idempotency-Key': 'request-1' })
    })
    expect(fetchMock).toHaveBeenNthCalledWith(1, expect.any(String), requestWithIdempotencyKey)
    expect(fetchMock).toHaveBeenNthCalledWith(2, expect.any(String), requestWithIdempotencyKey)
    expect(wrapper.get('form [role="status"]').text()).toContain('accepted and queued')
  })
})
