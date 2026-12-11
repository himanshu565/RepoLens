import { connection } from 'next/server'
import RepositoryForm from './repository-form'

export default async function HomePage() {
  await connection()
  const apiBase = process.env.REPOLENS_API_BASE ?? 'http://localhost:8000'

  return (
    <div className="site-shell">
      <header className="topbar">
        <a className="brand" href="#" aria-label="RepoLens home">
          <span className="brand-mark" aria-hidden="true">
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

        <nav className="navigation" aria-label="Main navigation">
          <a href="#how-it-works">How it works</a>
          <a href="#principles">Principles</a>
        </nav>

        <a className="topbar-cta" href="#connect">Explore your codebase <span aria-hidden="true">↗</span></a>
      </header>

      <main>
        <section className="hero" aria-labelledby="hero-title">
          <div className="hero-copy">
            <p className="eyebrow"><span className="eyebrow-dot" aria-hidden="true" /> CODEBASE CLARITY, WITHOUT THE GUESSWORK</p>
            <h1 id="hero-title">Get to know any codebase<span className="heading-period">.</span></h1>
            <p className="hero-description">
              A clearer view of your software starts here. RepoLens is being built to map repositories,
              surface how code fits together, and help teams find their footing faster.
            </p>

            <RepositoryForm apiBase={apiBase} />

            <div className="hero-note">
              <span className="note-icon" aria-hidden="true">✦</span>
              <p>Built for engineers who want context before they change a line.</p>
            </div>
          </div>

          <div className="visual-panel" aria-hidden="true">
            <div className="visual-topline">
              <span className="window-dots"><i /><i /><i /></span>
              <span>repository map</span>
              <span className="visual-live"><i /> CONCEPT</span>
            </div>
            <div className="map-canvas">
              <div className="map-grid" />
              <svg className="map-lines" viewBox="0 0 500 390" preserveAspectRatio="none">
                <path d="M250 185 115 108M250 185 385 105M250 185 125 280M250 185 383 276M250 185 250 65M115 108 64 48M115 108 68 167M385 105 438 52M385 105 442 165M125 280 72 337M125 280 192 340M383 276 436 337M383 276 318 342M250 65 250 24" />
                <path className="line-highlight" d="M250 185 385 105M250 185 125 280M115 108 68 167" />
              </svg>
              <div className="map-node node-core">
                <span className="node-core-mark"><span /><span /><span /></span>
                <span className="node-label">your-repository</span>
                <span className="node-meta">CODEBASE</span>
              </div>
              <div className="map-node node-auth"><span className="node-symbol">◇</span><span>auth</span></div>
              <div className="map-node node-api"><span className="node-symbol">⌘</span><span>api</span></div>
              <div className="map-node node-data"><span className="node-symbol">▤</span><span>data</span></div>
              <div className="map-node node-ui"><span className="node-symbol">◫</span><span>ui</span></div>
              <div className="map-node node-config"><span className="node-symbol">⚙</span><span>config</span></div>
              <div className="map-node node-types"><span className="node-symbol">T</span><span>types</span></div>
              <div className="map-node node-tests"><span className="node-symbol">✓</span><span>tests</span></div>
              <div className="map-node node-utils"><span className="node-symbol">∗</span><span>utils</span></div>
              <div className="map-caption"><span className="caption-line" /><span>Understand the connections</span></div>
            </div>
            <div className="visual-footer">
              <div><span className="footer-icon">⌘</span><span>Relationships at a glance</span></div>
              <span className="footer-count">A BETTER STARTING POINT</span>
            </div>
          </div>
        </section>

        <section id="how-it-works" className="workflow-section" aria-labelledby="workflow-title">
          <div className="section-intro">
            <p className="eyebrow">A LITTLE LESS DIGGING</p>
            <h2 id="workflow-title">From unfamiliar to understood.</h2>
            <p>RepoLens is designed to give you useful context, without asking you to run code you don't trust.</p>
          </div>
          <div className="workflow-grid">
            <article className="workflow-card">
              <span className="step-number">01</span>
              <span className="step-icon icon-repo" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none"><path d="M4 5.5h6l2 2h8v11H4zM4 8h16" /></svg>
              </span>
              <h3>Choose a repository</h3>
              <p>Start with a public GitHub URL. The first step is simple; your source stays yours.</p>
            </article>
            <article className="workflow-card">
              <span className="step-number">02</span>
              <span className="step-icon icon-map" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none"><circle cx="12" cy="12" r="2.5" /><circle cx="5" cy="6" r="1.5" /><circle cx="19" cy="6" r="1.5" /><circle cx="5" cy="18" r="1.5" /><circle cx="19" cy="18" r="1.5" /><path d="m10 10-4-3M14 10l4-3M10 14l-4 3m8-3 4 3" /></svg>
              </span>
              <h3>See how it fits together</h3>
              <p>Build a navigable map of files and relationships, with clear boundaries around what is known.</p>
            </article>
            <article className="workflow-card">
              <span className="step-number">03</span>
              <span className="step-icon icon-insight" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none"><path d="M5 19V9m7 10V5m7 14v-7M3 19.5h18" /></svg>
              </span>
              <h3>Find your next step</h3>
              <p>Explore grounded insights that help you orient yourself before making a change.</p>
            </article>
          </div>
        </section>

        <section id="principles" className="principles-section" aria-labelledby="principles-title">
          <div>
            <p className="eyebrow">CONTEXT YOU CAN TRUST</p>
            <h2 id="principles-title">Useful insight starts with thoughtful boundaries.</h2>
          </div>
          <div className="principles-list">
            <div><span aria-hidden="true">↗</span><p><strong>Source stays untouched.</strong> Repository code is analyzed as data, never executed.</p></div>
            <div><span aria-hidden="true">◎</span><p><strong>Evidence over guesswork.</strong> Make it clear what the code shows and where it comes from.</p></div>
            <div><span aria-hidden="true">⌁</span><p><strong>Built in careful steps.</strong> No pretending a feature is ready before it is.</p></div>
          </div>
        </section>
      </main>

      <footer className="footer">
        <a className="brand footer-brand" href="#" aria-label="RepoLens home">
          <span className="brand-mark" aria-hidden="true">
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
  )
}
