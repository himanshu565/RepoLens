import { defineConfig } from 'vitest/config'

export default defineConfig({
  oxc: {
    jsx: {
      runtime: 'automatic',
      importSource: 'react'
    }
  },
  test: {
    environment: 'happy-dom',
    include: ['tests/**/*.spec.tsx'],
    testTimeout: 10_000
  }
})
