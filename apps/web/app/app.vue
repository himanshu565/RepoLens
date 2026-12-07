<script setup lang="ts">
import { ref } from 'vue'

useHead({
  title: 'RepoLens — Get to know any codebase',
  meta: [{ name: 'description', content: 'Get a clearer view of your software with RepoLens codebase intelligence.' }]
})

const repositoryUrl = ref('')
const errorMessage = ref('')
const statusMessage = ref('')
const isSubmitting = ref(false)
const pendingSubmission = ref<{ url: string; idempotencyKey: string } | null>(null)

const ownerPattern = /^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$/
const repositoryPattern = /^[A-Za-z0-9._-]{1,100}$/
const repositoryUrlPattern = /^https:\/\/github\.com\/([^/?#]+)\/([^/?#]+)$/i

interface RepositorySubmissionResponse {
  repository_id: string
  job_id: string
  status: 'queued'
}

function clearMessages() {
  errorMessage.value = ''
  statusMessage.value = ''
}

function getApiErrorMessage(payload: unknown): string | undefined {
  if (!payload || typeof payload !== 'object') {
    return
  }

  const detail = (payload as Record<string, unknown>).detail
  if (!detail || typeof detail !== 'object') {
    return
  }

  const message = (detail as Record<string, unknown>).message
  return typeof message === 'string' ? message : undefined
}

function isRepositorySubmissionResponse(payload: unknown): payload is RepositorySubmissionResponse {
  if (!payload || typeof payload !== 'object') {
    return false
  }

  const response = payload as Record<string, unknown>
  return typeof response.repository_id === 'string'
    && typeof response.job_id === 'string'
    && response.status === 'queued'
}

function handleRepositoryInput() {
  clearMessages()
  pendingSubmission.value = null
}

async function submitRepository() {
  clearMessages()

  if (!repositoryUrl.value) {
    errorMessage.value = 'Enter a GitHub repository URL to continue.'
    return
  }

  const match = repositoryUrlPattern.exec(repositoryUrl.value)
  const owner = match?.[1]
  const repository = match?.[2]
  const isValidOwner = owner && ownerPattern.test(owner) && !owner.includes('--')
  const isValidRepository = repository
    && repositoryPattern.test(repository)
    && repository !== '.'
    && repository !== '..'
    && !repository.includes('%')

  if (!match || !isValidOwner || !isValidRepository || repositoryUrl.value !== repositoryUrl.value.trim()) {
    errorMessage.value = 'Enter a valid HTTPS GitHub URL in the format github.com/owner/repository.'
    return
  }

  const submission = pendingSubmission.value?.url === repositoryUrl.value
    ? pendingSubmission.value
    : { url: repositoryUrl.value, idempotencyKey: crypto.randomUUID() }
  pendingSubmission.value = submission
  isSubmitting.value = true

  try {
    const config = useRuntimeConfig()
    const apiBase = config.public.apiBase.replace(/\/$/, '')
    const response = await fetch(`${apiBase}/api/v1/repositories`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Idempotency-Key': submission.idempotencyKey
      },
      body: JSON.stringify({ github_url: repositoryUrl.value })
    })
    const payload: unknown = await response.json()

    if (!response.ok) {
      errorMessage.value = getApiErrorMessage(payload) ?? `Repository submission failed (HTTP ${response.status}).`
      return
    }

    if (response.status !== 202 || !isRepositorySubmissionResponse(payload)) {
      errorMessage.value = 'RepoLens returned an unexpected response. Please try again.'
      return
    }

    statusMessage.value = `Repository submission accepted and queued (job ID: ${payload.job_id}).`
  } catch (error) {
    if (error instanceof TypeError) {
      errorMessage.value = 'Could not reach the RepoLens API. Check your connection and try again.'
    } else if (error instanceof SyntaxError) {
      errorMessage.value = 'RepoLens returned an unreadable response. Please try again.'
    } else {
      throw error
    }
  } finally {
    isSubmitting.value = false
  }
}
</script>

<template>
  <div class="site-shell">
    <NuxtRouteAnnouncer />

    <header class="topbar">
      <a class="brand" href="#" aria-label="RepoLens home">
        <span class="brand-mark" aria-hidden="true">
          <svg viewBox="0 0 32 32" fill="none">
            <path d="M7 8.5h11.5a3 3 0 0 1 3 3v12M25 8.5h-3.5a3 3 0 0 0-3 3v.5M7 23.5h6.5a3 3 0 0 0 3-3v-4" />
            <circle cx="7" cy="8.5" r="2.5" />
            <circle cx="25" cy="8.5" r="2.5" />
            <circle cx="7" cy="23.5" r="2.5" />
            <circle cx="21.5" cy="23.5" r="2.5" />
            <circle cx="16.5" cy="13" r="2.5" />
          </svg>
        </span>
        <span>RepoLens</span>
      </a>

      <nav class="navigation" aria-label="Main navigation">
        <a href="#how-it-works">How it works</a>
        <a href="#principles">Principles</a>
      </nav>

      <a class="topbar-cta" href="#connect">Explore your codebase <span aria-hidden="true">↗</span></a>
    </header>

    <main>
      <section class="hero" aria-labelledby="hero-title">
        <div class="hero-copy">
          <p class="eyebrow"><span class="eyebrow-dot" aria-hidden="true"></span> CODEBASE CLARITY, WITHOUT THE GUESSWORK</p>
          <h1 id="hero-title">Get to know any codebase<span class="heading-period">.</span></h1>
          <p class="hero-description">
            A clearer view of your software starts here. RepoLens is being built to map repositories,
            surface how code fits together, and help teams find their footing faster.
          </p>

          <form id="connect" class="repository-form" novalidate :aria-busy="isSubmitting" @submit.prevent="submitRepository">
            <label for="repository-url">Start with a public GitHub repository</label>
            <div class="input-row">
              <span class="input-icon" aria-hidden="true">
                <svg viewBox="0 0 20 20" fill="none">
                  <path d="M7.5 12.5 12.5 7.5M6.25 14.5l-1 1a3.182 3.182 0 0 1-4.5-4.5l4-4a3.182 3.182 0 0 1 4.5 0M13.75 5.5l1-1a3.182 3.182 0 0 1 4.5 4.5l-4 4a3.182 3.182 0 0 1-4.5 0" transform="translate(1 0)" />
                </svg>
              </span>
              <input
                id="repository-url"
                v-model="repositoryUrl"
                type="text"
                inputmode="url"
                autocomplete="url"
                placeholder="https://github.com/owner/repository"
                :disabled="isSubmitting"
                :aria-invalid="Boolean(errorMessage)"
                :aria-describedby="errorMessage ? 'repository-feedback' : 'repository-hint'"
                @input="handleRepositoryInput"
              >
              <button type="submit" :disabled="isSubmitting">
                {{ isSubmitting ? 'Submitting…' : 'Submit repository' }}
                <span aria-hidden="true">→</span>
              </button>
            </div>
            <p v-if="errorMessage" id="repository-feedback" class="form-feedback form-error" role="alert">
              {{ errorMessage }}
            </p>
            <p v-else-if="statusMessage" id="repository-feedback" class="form-feedback form-status" role="status">
              {{ statusMessage }}
            </p>
            <p v-else id="repository-hint" class="form-hint">
              Public GitHub URLs are sent to RepoLens for processing; your browser does not upload source code.
            </p>
          </form>

          <div class="hero-note">
            <span class="note-icon" aria-hidden="true">✦</span>
            <p>Built for engineers who want context before they change a line.</p>
          </div>
        </div>

        <div class="visual-panel" aria-hidden="true">
          <div class="visual-topline">
            <span class="window-dots"><i></i><i></i><i></i></span>
            <span>repository map</span>
            <span class="visual-live"><i></i> CONCEPT</span>
          </div>
          <div class="map-canvas">
            <div class="map-grid"></div>
            <svg class="map-lines" viewBox="0 0 500 390" preserveAspectRatio="none">
              <path d="M250 185 115 108M250 185 385 105M250 185 125 280M250 185 383 276M250 185 250 65M115 108 64 48M115 108 68 167M385 105 438 52M385 105 442 165M125 280 72 337M125 280 192 340M383 276 436 337M383 276 318 342M250 65 250 24" />
              <path class="line-highlight" d="M250 185 385 105M250 185 125 280M115 108 68 167" />
            </svg>
            <div class="map-node node-core">
              <span class="node-core-mark"><span></span><span></span><span></span></span>
              <span class="node-label">your-repository</span>
              <span class="node-meta">CODEBASE</span>
            </div>
            <div class="map-node node-auth"><span class="node-symbol">◇</span><span>auth</span></div>
            <div class="map-node node-api"><span class="node-symbol">⌘</span><span>api</span></div>
            <div class="map-node node-data"><span class="node-symbol">▤</span><span>data</span></div>
            <div class="map-node node-ui"><span class="node-symbol">◫</span><span>ui</span></div>
            <div class="map-node node-config"><span class="node-symbol">⚙</span><span>config</span></div>
            <div class="map-node node-types"><span class="node-symbol">T</span><span>types</span></div>
            <div class="map-node node-tests"><span class="node-symbol">✓</span><span>tests</span></div>
            <div class="map-node node-utils"><span class="node-symbol">∗</span><span>utils</span></div>
            <div class="map-caption"><span class="caption-line"></span><span>Understand the connections</span></div>
          </div>
          <div class="visual-footer">
            <div><span class="footer-icon">⌘</span><span>Relationships at a glance</span></div>
            <span class="footer-count">A BETTER STARTING POINT</span>
          </div>
        </div>
      </section>

      <section id="how-it-works" class="workflow-section" aria-labelledby="workflow-title">
        <div class="section-intro">
          <p class="eyebrow">A LITTLE LESS DIGGING</p>
          <h2 id="workflow-title">From unfamiliar to understood.</h2>
          <p>RepoLens is designed to give you useful context, without asking you to run code you don't trust.</p>
        </div>
        <div class="workflow-grid">
          <article class="workflow-card">
            <span class="step-number">01</span>
            <span class="step-icon icon-repo" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none"><path d="M4 5.5h6l2 2h8v11H4zM4 8h16" /></svg>
            </span>
            <h3>Choose a repository</h3>
            <p>Start with a public GitHub URL. The first step is simple; your source stays yours.</p>
          </article>
          <article class="workflow-card">
            <span class="step-number">02</span>
            <span class="step-icon icon-map" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none"><circle cx="12" cy="12" r="2.5" /><circle cx="5" cy="6" r="1.5" /><circle cx="19" cy="6" r="1.5" /><circle cx="5" cy="18" r="1.5" /><circle cx="19" cy="18" r="1.5" /><path d="m10 10-4-3M14 10l4-3M10 14l-4 3m8-3 4 3" /></svg>
            </span>
            <h3>See how it fits together</h3>
            <p>Build a navigable map of files and relationships, with clear boundaries around what is known.</p>
          </article>
          <article class="workflow-card">
            <span class="step-number">03</span>
            <span class="step-icon icon-insight" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none"><path d="M5 19V9m7 10V5m7 14v-7M3 19.5h18" /></svg>
            </span>
            <h3>Find your next step</h3>
            <p>Explore grounded insights that help you orient yourself before making a change.</p>
          </article>
        </div>
      </section>

      <section id="principles" class="principles-section" aria-labelledby="principles-title">
        <div>
          <p class="eyebrow">CONTEXT YOU CAN TRUST</p>
          <h2 id="principles-title">Useful insight starts with thoughtful boundaries.</h2>
        </div>
        <div class="principles-list">
          <div><span aria-hidden="true">↗</span><p><strong>Source stays untouched.</strong> Repository code is analyzed as data, never executed.</p></div>
          <div><span aria-hidden="true">◎</span><p><strong>Evidence over guesswork.</strong> Make it clear what the code shows and where it comes from.</p></div>
          <div><span aria-hidden="true">⌁</span><p><strong>Built in careful steps.</strong> No pretending a feature is ready before it is.</p></div>
        </div>
      </section>
    </main>

    <footer class="footer">
      <a class="brand footer-brand" href="#" aria-label="RepoLens home">
        <span class="brand-mark" aria-hidden="true">
          <svg viewBox="0 0 32 32" fill="none">
            <path d="M7 8.5h11.5a3 3 0 0 1 3 3v12M25 8.5h-3.5a3 3 0 0 0-3 3v.5M7 23.5h6.5a3 3 0 0 0 3-3v-4" />
            <circle cx="7" cy="8.5" r="2.5" /><circle cx="25" cy="8.5" r="2.5" />
            <circle cx="7" cy="23.5" r="2.5" /><circle cx="21.5" cy="23.5" r="2.5" />
            <circle cx="16.5" cy="13" r="2.5" />
          </svg>
        </span>
        <span>RepoLens</span>
      </a>
      <p>Made for the moment before “I’ll just take a look.”</p>
      <a href="#connect">Check a repository URL <span aria-hidden="true">↑</span></a>
    </footer>
  </div>
</template>

<style>
:root {
  color-scheme: light;
  font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  color: #172521;
  background: #f7f8f5;
  font-synthesis: none;
  text-rendering: optimizeLegibility;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
  scroll-behavior: smooth;
}

* { box-sizing: border-box; }
body { margin: 0; min-width: 320px; }
button, input { font: inherit; }
a { color: inherit; text-decoration: none; }
a:focus-visible, button:focus-visible, input:focus-visible {
  outline: 3px solid #13aa8e;
  outline-offset: 4px;
}

.site-shell { overflow: hidden; }
.topbar {
  height: 82px;
  max-width: 1280px;
  padding: 0 40px;
  margin: 0 auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 1px solid #e8ebe6;
}
.brand { display: inline-flex; gap: 10px; align-items: center; font: 800 20px Inter, ui-sans-serif, system-ui, sans-serif; letter-spacing: -1px; }
.brand-mark { width: 31px; height: 31px; display: grid; place-items: center; border-radius: 9px; background: #173c34; }
.brand-mark svg { width: 26px; stroke: #b6f0dc; stroke-width: 1.7; }
.brand-mark circle { fill: #b6f0dc; stroke: #173c34; stroke-width: 1.2; }
.navigation { display: flex; gap: 36px; margin-left: 55px; color: #63716b; font-size: 13px; font-weight: 600; }
.navigation a:hover, .footer > a:last-child:hover { color: #087c68; }
.topbar-cta { padding: 11px 16px; border: 1px solid #dfe5df; border-radius: 7px; color: #28443c; font-size: 12px; font-weight: 700; }
.topbar-cta span { margin-left: 8px; color: #0e967a; }

.hero {
  max-width: 1280px;
  min-height: 625px;
  padding: 76px 40px 72px;
  margin: 0 auto;
  display: grid;
  grid-template-columns: minmax(0, .92fr) minmax(480px, 1.08fr);
  gap: 66px;
  align-items: center;
}
.hero-copy { max-width: 525px; }
.eyebrow { margin: 0; color: #16836e; font: 500 10px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; letter-spacing: 1.05px; }
.hero-copy > .eyebrow { display: flex; align-items: center; gap: 9px; }
.eyebrow-dot { width: 7px; height: 7px; border-radius: 50%; background: #24ad8e; box-shadow: 0 0 0 4px #dff3ea; }
h1, h2, h3, p { margin-top: 0; }
h1, h2 { font-family: Inter, ui-sans-serif, system-ui, sans-serif; letter-spacing: -1.7px; }
h1 { max-width: 520px; margin: 22px 0 18px; font-size: clamp(42px, 5vw, 61px); line-height: 1.08; font-weight: 700; }
.heading-period { color: #14a384; }
.hero-description { max-width: 475px; margin-bottom: 31px; color: #63706b; font-size: 15px; line-height: 1.75; }
.repository-form { max-width: 512px; }
.repository-form label { display: block; margin-bottom: 9px; color: #33423c; font-size: 12px; font-weight: 700; }
.input-row { min-height: 58px; padding: 6px; display: flex; align-items: center; gap: 10px; border: 1px solid #dce3dc; border-radius: 8px; background: #fff; box-shadow: 0 5px 16px #2747370b; }
.input-row:focus-within { border-color: #51b89f; box-shadow: 0 0 0 3px #30a78b1c; }
.input-icon { width: 18px; height: 18px; margin-left: 9px; flex: 0 0 auto; color: #84918b; }
.input-icon svg { width: 18px; stroke: currentColor; stroke-width: 1.5; stroke-linecap: round; stroke-linejoin: round; }
.input-row input { min-width: 0; flex: 1; border: 0; outline: 0; color: #23332d; font-size: 12px; }
.input-row input::placeholder { color: #a0aaa4; }
.input-row input:focus-visible { outline: none; }
.input-row button { min-height: 43px; padding: 0 16px; display: inline-flex; align-items: center; justify-content: center; gap: 13px; border: 0; border-radius: 5px; background: #173c34; color: #fff; font-size: 12px; font-weight: 700; cursor: pointer; transition: background .2s ease, transform .2s ease; }
.input-row button:hover { background: #0e5a49; transform: translateY(-1px); }
.input-row button span { color: #8de0c6; font-size: 16px; }
.form-hint, .form-feedback { min-height: 18px; margin: 10px 0 0; color: #87918c; font-size: 11px; }
.form-error { color: #a23838; }
.form-status { color: #126d59; }
.hero-note { display: flex; align-items: center; gap: 10px; margin-top: 36px; color: #83908a; font-size: 11px; }
.hero-note p { margin: 0; }
.note-icon { color: #d29d48; font-size: 17px; }

.visual-panel { min-width: 0; overflow: hidden; border: 1px solid #27483e; border-radius: 13px; background: #102b26; color: #c9d9d2; box-shadow: 0 24px 60px #12382c20; }
.visual-topline { height: 44px; padding: 0 17px; display: flex; align-items: center; gap: 12px; border-bottom: 1px solid #ffffff12; color: #91a69c; font: 10px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }
.window-dots { display: flex; gap: 4px; }
.window-dots i { width: 6px; height: 6px; border-radius: 50%; background: #54736a; }
.window-dots i:first-child { background: #d5816d; }
.window-dots i:nth-child(2) { background: #c7a668; }
.window-dots i:nth-child(3) { background: #7ab59b; }
.visual-live { margin-left: auto; display: flex; align-items: center; gap: 6px; color: #88b9a5; font-size: 8px; letter-spacing: .8px; }
.visual-live i { width: 5px; height: 5px; border-radius: 50%; background: #60d1a5; }
.map-canvas { height: 358px; position: relative; overflow: hidden; }
.map-grid { position: absolute; inset: 0; opacity: .14; background-image: linear-gradient(#9cbaaa1c 1px, transparent 1px), linear-gradient(90deg, #9cbaaa1c 1px, transparent 1px); background-size: 30px 30px; mask-image: radial-gradient(ellipse at center, #000 10%, transparent 78%); }
.map-lines { position: absolute; inset: 0; width: 100%; height: 100%; }
.map-lines path { fill: none; stroke: #50776a; stroke-width: 1.15; stroke-dasharray: 4 4; }
.map-lines .line-highlight { stroke: #4bc49b; stroke-dasharray: 0; opacity: .8; }
.map-node { position: absolute; z-index: 1; display: flex; align-items: center; gap: 6px; padding: 7px 9px; border: 1px solid #396055; border-radius: 6px; background: #183a32; color: #d1e4da; font: 9px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; box-shadow: 0 5px 12px #071a1666; }
.node-core { left: 50%; top: 50%; width: 142px; height: 63px; transform: translate(-50%, -50%); flex-direction: column; justify-content: center; gap: 4px; border-color: #45ac89; background: #1b493d; }
.node-core-mark { display: flex; gap: 3px; align-items: center; height: 13px; }
.node-core-mark span { width: 5px; height: 5px; border: 1px solid #8ce0bd; border-radius: 50%; }
.node-core-mark span:nth-child(2) { width: 8px; height: 8px; background: #4bc49b; }
.node-label { color: #e4f2e9; font-size: 9px; }
.node-meta { color: #79b89d; font-size: 7px; letter-spacing: 1px; }
.node-symbol { color: #78caaa; font-size: 12px; }
.node-auth { left: 16%; top: 23%; }
.node-api { right: 15%; top: 22%; }
.node-data { left: 19%; bottom: 17%; }
.node-ui { right: 18%; bottom: 18%; }
.node-config { left: 7%; top: 5%; }
.node-types { right: 7%; top: 5%; }
.node-tests { left: 7%; bottom: 4%; }
.node-utils { right: 7%; bottom: 4%; }
.map-caption { position: absolute; left: 50%; bottom: 12px; transform: translateX(-50%); display: flex; align-items: center; gap: 7px; color: #759287; font: 8px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; white-space: nowrap; }
.caption-line { width: 16px; height: 1px; background: #4ec29a; }
.visual-footer { height: 49px; padding: 0 17px; display: flex; justify-content: space-between; align-items: center; border-top: 1px solid #ffffff12; color: #9ab0a5; font: 9px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }
.visual-footer > div { display: flex; align-items: center; gap: 8px; }
.footer-icon { width: 19px; height: 19px; display: grid; place-items: center; border-radius: 4px; background: #285447; color: #9ee4c5; }
.footer-count { color: #6f9184; font-size: 8px; letter-spacing: .4px; }

.workflow-section { padding: 94px 40px 100px; background: #fff; }
.section-intro { max-width: 1280px; margin: 0 auto 43px; }
.section-intro h2 { margin: 12px 0 9px; font-size: 34px; line-height: 1.2; }
.section-intro > p:last-child { max-width: 530px; margin: 0; color: #75817b; font-size: 13px; line-height: 1.7; }
.workflow-grid { max-width: 1280px; margin: 0 auto; display: grid; grid-template-columns: repeat(3, 1fr); gap: 17px; }
.workflow-card { min-height: 218px; padding: 24px; position: relative; border: 1px solid #e9ede8; border-radius: 9px; background: #fff; }
.step-number { position: absolute; right: 22px; top: 23px; color: #b5c1ba; font: 10px 'DM Mono', monospace; }
.step-icon { width: 39px; height: 39px; margin-bottom: 19px; display: grid; place-items: center; border-radius: 8px; background: #e8f4ee; color: #16856d; }
.step-icon svg { width: 21px; stroke: currentColor; stroke-width: 1.5; stroke-linecap: round; stroke-linejoin: round; }
.icon-map { background: #eff1e4; color: #898b4c; }
.icon-insight { background: #f5eee3; color: #b07e3c; }
.workflow-card h3 { margin-bottom: 8px; font: 700 14px Inter, ui-sans-serif, system-ui, sans-serif; letter-spacing: -.3px; }
.workflow-card p { max-width: 290px; margin: 0; color: #7a8580; font-size: 11px; line-height: 1.7; }

.principles-section { max-width: 1280px; min-height: 260px; margin: 0 auto; padding: 82px 40px; display: grid; grid-template-columns: 1fr 1fr; gap: 60px; align-items: center; }
.principles-section h2 { max-width: 490px; margin: 13px 0 0; font-size: 31px; line-height: 1.24; }
.principles-list { display: grid; gap: 15px; }
.principles-list > div { display: flex; align-items: flex-start; gap: 12px; }
.principles-list > div > span { width: 24px; height: 24px; flex: 0 0 auto; display: grid; place-items: center; border: 1px solid #d8e6dc; border-radius: 50%; color: #16856d; font-size: 12px; }
.principles-list p { margin: 2px 0 0; color: #728078; font-size: 11px; line-height: 1.6; }
.principles-list strong { color: #33433b; }
.footer { min-height: 82px; padding: 20px 40px; display: flex; align-items: center; justify-content: space-between; border-top: 1px solid #e7ebe6; }
.footer-brand { font-size: 16px; }
.footer-brand .brand-mark { width: 27px; height: 27px; border-radius: 7px; }
.footer-brand .brand-mark svg { width: 23px; }
.footer > p { margin: 0; color: #86918b; font-size: 10px; }
.footer > a:last-child { color: #52635a; font-size: 10px; font-weight: 700; }
.footer > a:last-child span { margin-left: 5px; color: #14876c; }

@media (max-width: 900px) {
  .hero { grid-template-columns: minmax(0, .9fr) minmax(360px, 1.1fr); gap: 30px; padding-right: 28px; padding-left: 28px; }
  .node-config, .node-types, .node-tests, .node-utils { display: none; }
  .map-lines path:not(.line-highlight) { opacity: .6; }
  .topbar { padding-right: 28px; padding-left: 28px; }
}
@media (max-width: 700px) {
  .topbar { height: 70px; padding: 0 20px; }
  .navigation { display: none; }
  .topbar-cta { padding: 9px 11px; font-size: 10px; }
  .hero { min-height: auto; padding: 58px 20px 62px; grid-template-columns: 1fr; gap: 42px; }
  .hero-copy { max-width: 560px; }
  h1 { max-width: 480px; font-size: clamp(43px, 11vw, 58px); }
  .hero-description { font-size: 14px; }
  .visual-panel { width: 100%; max-width: 560px; margin: 0 auto; }
  .map-canvas { height: 310px; }
  .workflow-section { padding: 70px 20px; }
  .section-intro { margin-bottom: 30px; }
  .section-intro h2 { font-size: 29px; }
  .workflow-grid { grid-template-columns: 1fr; gap: 12px; }
  .workflow-card { min-height: auto; padding: 20px; }
  .step-icon { margin-bottom: 13px; }
  .principles-section { padding: 70px 20px; grid-template-columns: 1fr; gap: 30px; }
  .principles-section h2 { font-size: 29px; }
  .footer { padding: 22px 20px; flex-wrap: wrap; gap: 16px; }
  .footer > p { order: 1; width: 100%; }
}
@media (max-width: 420px) {
  .brand { font-size: 18px; }
  .topbar-cta { font-size: 9px; }
  .input-row { gap: 6px; }
  .input-icon { margin-left: 5px; }
  .input-row input { font-size: 10px; }
  .input-row button { min-height: 40px; padding: 0 10px; gap: 7px; font-size: 10px; }
  .map-canvas { height: 270px; }
  .node-auth { left: 8%; }
  .node-api { right: 8%; }
  .node-data { left: 8%; }
  .node-ui { right: 8%; }
}
@media (prefers-reduced-motion: reduce) {
  :root { scroll-behavior: auto; }
  *, *::before, *::after { transition-duration: .01ms !important; animation-duration: .01ms !important; animation-iteration-count: 1 !important; }
}
</style>
