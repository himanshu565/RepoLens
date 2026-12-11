import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, jest } from '@jest/globals'
import RepositoryForm from '../app/repository-form'

const originalFetch = globalThis.fetch

function mockResponse(body: object, status: number): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body
  } as Response
}

afterEach(() => {
  cleanup()
  jest.restoreAllMocks()
  if (originalFetch) {
    globalThis.fetch = originalFetch
  } else {
    Reflect.deleteProperty(globalThis, 'fetch')
  }
})

describe('RepoLens repository form', () => {
  it('renders the repository form', () => {
    render(<RepositoryForm apiBase="http://localhost:8000" />)

    expect(screen.getByText('Start with a public GitHub repository')).toBeTruthy()
    expect(screen.getByPlaceholderText('https://github.com/owner/repository')).toBeTruthy()
    expect(screen.getByRole('button', { name: /submit repository/i })).toBeTruthy()
  })

  it('shows inline validation for an empty submission', () => {
    render(<RepositoryForm apiBase="http://localhost:8000" />)

    const input = screen.getByLabelText('Start with a public GitHub repository')
    fireEvent.submit(input.closest('form')!)

    expect(screen.getByRole('alert').textContent).toContain('Enter a GitHub repository URL')
    expect(input.getAttribute('aria-invalid')).toBe('true')
  })

  it('rejects malformed or non-canonical URLs and preserves the value', () => {
    render(<RepositoryForm apiBase="http://localhost:8000" />)
    const input = screen.getByLabelText('Start with a public GitHub repository') as HTMLInputElement
    const invalidUrl = 'http://github.com/acme/widget?tab=readme'

    fireEvent.change(input, { target: { value: invalidUrl } })
    fireEvent.submit(input.closest('form')!)

    expect(screen.getByRole('alert').textContent).toContain('valid HTTPS GitHub URL')
    expect(input.value).toBe(invalidUrl)
  })

  it('submits a valid URL with an idempotency key and reports the queued job', async () => {
    jest.spyOn(crypto, 'randomUUID').mockReturnValue('request-1')
    const fetchMock = jest.fn<typeof fetch>().mockResolvedValue(mockResponse({
      repository_id: 'repository-1',
      job_id: 'job-1',
      status: 'queued'
    }, 202))
    globalThis.fetch = fetchMock
    render(<RepositoryForm apiBase="http://localhost:8000/" />)
    const input = screen.getByLabelText('Start with a public GitHub repository')

    fireEvent.change(input, { target: { value: 'https://github.com/Acme/widget' } })
    fireEvent.submit(input.closest('form')!)

    await waitFor(() => expect(screen.getByRole('status').textContent).toContain('accepted and queued'))
    expect(fetchMock).toHaveBeenCalledWith('http://localhost:8000/api/v1/repositories', expect.objectContaining({
      method: 'POST',
      headers: expect.objectContaining({ 'Idempotency-Key': 'request-1' }),
      body: JSON.stringify({ github_url: 'https://github.com/Acme/widget' })
    }))
    expect(screen.getByRole('status').textContent).toContain('job-1')
    expect(input).toHaveProperty('value', 'https://github.com/Acme/widget')
  })

  it('shows API errors instead of reporting successful submission', async () => {
    jest.spyOn(crypto, 'randomUUID').mockReturnValue('request-1')
    globalThis.fetch = jest.fn<typeof fetch>().mockResolvedValue(mockResponse({
      detail: { code: 'ingestion_already_active', message: 'An ingestion for this repository is already active.' }
    }, 409))
    render(<RepositoryForm apiBase="http://localhost:8000" />)
    const input = screen.getByLabelText('Start with a public GitHub repository')

    fireEvent.change(input, { target: { value: 'https://github.com/Acme/widget' } })
    fireEvent.submit(input.closest('form')!)

    await waitFor(() => expect(screen.getByRole('alert').textContent).toContain('already active'))
    expect(screen.queryByRole('status')).toBeNull()
  })

  it('reuses the idempotency key when retrying after a network error', async () => {
    jest.spyOn(crypto, 'randomUUID').mockReturnValue('request-1')
    const fetchMock = jest.fn<typeof fetch>()
      .mockRejectedValueOnce(new TypeError('Network unavailable'))
      .mockResolvedValueOnce(mockResponse({
        repository_id: 'repository-1',
        job_id: 'job-1',
        status: 'queued'
      }, 202))
    globalThis.fetch = fetchMock
    render(<RepositoryForm apiBase="http://localhost:8000" />)
    const input = screen.getByLabelText('Start with a public GitHub repository')
    const form = input.closest('form')!

    fireEvent.change(input, { target: { value: 'https://github.com/Acme/widget' } })
    fireEvent.submit(form)
    await waitFor(() => expect(screen.getByRole('alert').textContent).toContain('Could not reach the RepoLens API'))

    fireEvent.submit(form)

    await waitFor(() => expect(screen.getByRole('status').textContent).toContain('accepted and queued'))
    const requestWithIdempotencyKey = expect.objectContaining({
      headers: expect.objectContaining({ 'Idempotency-Key': 'request-1' })
    })
    expect(fetchMock).toHaveBeenNthCalledWith(1, expect.any(String), requestWithIdempotencyKey)
    expect(fetchMock).toHaveBeenNthCalledWith(2, expect.any(String), requestWithIdempotencyKey)
  })
})
