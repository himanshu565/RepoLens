'use client'

import { useState, type FormEvent } from 'react'

interface RepositorySubmissionResponse {
  repository_id: string
  job_id: string
  status: 'queued'
}

interface RepositoryFormProps {
  apiBase: string
}

const ownerPattern = /^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$/
const repositoryPattern = /^[A-Za-z0-9._-]{1,100}$/
const repositoryUrlPattern = /^https:\/\/github\.com\/([^/?#]+)\/([^/?#]+)$/i

function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === 'object'
}

function getApiErrorMessage(payload: unknown): string | undefined {
  if (!isRecord(payload) || !isRecord(payload.detail)) {
    return
  }

  return typeof payload.detail.message === 'string' ? payload.detail.message : undefined
}

function isRepositorySubmissionResponse(payload: unknown): payload is RepositorySubmissionResponse {
  return isRecord(payload)
    && typeof payload.repository_id === 'string'
    && typeof payload.job_id === 'string'
    && payload.status === 'queued'
}

export default function RepositoryForm({ apiBase }: RepositoryFormProps) {
  const [repositoryUrl, setRepositoryUrl] = useState('')
  const [errorMessage, setErrorMessage] = useState('')
  const [statusMessage, setStatusMessage] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [pendingSubmission, setPendingSubmission] = useState<{ url: string; idempotencyKey: string } | null>(null)

  function clearMessages() {
    setErrorMessage('')
    setStatusMessage('')
  }

  function handleRepositoryInput(value: string) {
    setRepositoryUrl(value)
    clearMessages()
    setPendingSubmission(null)
  }

  async function submitRepository(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    clearMessages()

    if (!repositoryUrl) {
      setErrorMessage('Enter a GitHub repository URL to continue.')
      return
    }

    const match = repositoryUrlPattern.exec(repositoryUrl)
    const owner = match?.[1]
    const repository = match?.[2]
    const isValidOwner = owner && ownerPattern.test(owner) && !owner.includes('--')
    const isValidRepository = repository
      && repositoryPattern.test(repository)
      && repository !== '.'
      && repository !== '..'
      && !repository.includes('%')

    if (!match || !isValidOwner || !isValidRepository || repositoryUrl !== repositoryUrl.trim()) {
      setErrorMessage('Enter a valid HTTPS GitHub URL in the format github.com/owner/repository.')
      return
    }

    const submission = pendingSubmission?.url === repositoryUrl
      ? pendingSubmission
      : { url: repositoryUrl, idempotencyKey: crypto.randomUUID() }
    setPendingSubmission(submission)
    setIsSubmitting(true)

    try {
      const base = apiBase.replace(/\/$/, '')
      const response = await fetch(`${base}/api/v1/repositories`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Idempotency-Key': submission.idempotencyKey
        },
        body: JSON.stringify({ github_url: repositoryUrl })
      })
      const payload: unknown = await response.json()

      if (!response.ok) {
        setErrorMessage(getApiErrorMessage(payload) ?? `Repository submission failed (HTTP ${response.status}).`)
        return
      }

      if (response.status !== 202 || !isRepositorySubmissionResponse(payload)) {
        setErrorMessage('RepoLens returned an unexpected response. Please try again.')
        return
      }

      setStatusMessage(`Repository submission accepted and queued (job ID: ${payload.job_id}).`)
    } catch (error) {
      if (error instanceof TypeError) {
        setErrorMessage('Could not reach the RepoLens API. Check your connection and try again.')
      } else if (error instanceof SyntaxError) {
        setErrorMessage('RepoLens returned an unreadable response. Please try again.')
      } else {
        throw error
      }
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <form id="connect" className="repository-form" noValidate aria-busy={isSubmitting} onSubmit={submitRepository}>
      <label htmlFor="repository-url">Start with a public GitHub repository</label>
      <div className="input-row">
        <span className="input-icon" aria-hidden="true">
          <svg viewBox="0 0 20 20" fill="none">
            <path d="M7.5 12.5 12.5 7.5M6.25 14.5l-1 1a3.182 3.182 0 0 1-4.5-4.5l4-4a3.182 3.182 0 0 1 4.5 0M13.75 5.5l1-1a3.182 3.182 0 0 1 4.5 4.5l-4 4a3.182 3.182 0 0 1-4.5 0" transform="translate(1 0)" />
          </svg>
        </span>
        <input
          id="repository-url"
          value={repositoryUrl}
          type="text"
          inputMode="url"
          autoComplete="url"
          placeholder="https://github.com/owner/repository"
          disabled={isSubmitting}
          aria-invalid={Boolean(errorMessage)}
          aria-describedby={errorMessage || statusMessage ? 'repository-feedback' : 'repository-hint'}
          onChange={event => handleRepositoryInput(event.currentTarget.value)}
        />
        <button type="submit" disabled={isSubmitting}>
          {isSubmitting ? 'Submitting…' : 'Submit repository'}
          <span aria-hidden="true">→</span>
        </button>
      </div>
      {errorMessage ? (
        <p id="repository-feedback" className="form-feedback form-error" role="alert">{errorMessage}</p>
      ) : statusMessage ? (
        <p id="repository-feedback" className="form-feedback form-status" role="status">{statusMessage}</p>
      ) : (
        <p id="repository-hint" className="form-hint">
          Public GitHub URLs are sent to RepoLens for processing; your browser does not upload source code.
        </p>
      )}
    </form>
  )
}
