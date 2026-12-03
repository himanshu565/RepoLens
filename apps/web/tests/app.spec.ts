import { mountSuspended } from '@nuxt/test-utils/runtime'
import { describe, expect, it } from 'vitest'
import App from '../app/app.vue'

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

  it('validates canonical URLs without claiming an unimplemented submission succeeded', async () => {
    const wrapper = await mountSuspended(App)
    const input = wrapper.get('input')

    await input.setValue('https://github.com/Acme/widget')
    await wrapper.get('form').trigger('submit')

    expect(wrapper.get('form [role="status"]').text()).toContain('The URL is valid')
    expect(wrapper.get('form [role="status"]').text()).toContain('not available yet')
    expect(input.element.value).toBe('https://github.com/Acme/widget')
  })
})
