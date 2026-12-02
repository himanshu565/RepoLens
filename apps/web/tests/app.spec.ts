// Runtime validation coverage for the currently generated Nuxt application shell.
import { mountSuspended } from '@nuxt/test-utils/runtime'
import { describe, expect, it } from 'vitest'
import App from '../app/app.vue'

describe('Nuxt application shell', () => {
  it('renders the welcome screen and its getting-started links', async () => {
    const wrapper = await mountSuspended(App)

    expect(wrapper.text()).toContain('Get started')
    expect(wrapper.text()).toContain('Documentation')
  })
})
