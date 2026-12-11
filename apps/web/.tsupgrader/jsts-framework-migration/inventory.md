# Source inventory

## Scope and framework pair

- Repository: `RepoLens` npm workspace.
- Package: `apps/web` (`web`).
- Source: Nuxt 4.7.1, Vue 3.5.46, Vue Router 5.5.3.
- Target: Next.js App Router with React and Jest for unit tests. No curated Nuxt-to-Next guide exists in this migration skill; use the official Next.js App Router documentation.
- Migration scope: the web package and its root-workspace scripts. The FastAPI API and ingestion worker are out of scope.

## Source units

| Family | Exact inventory | Source |
| --- | --- | --- |
| Public routes | 1 route: `/`, provided by the single Nuxt `app.vue` | `app/app.vue` |
| Shared page shell and visual sections | 1 page with header/navigation, hero/form, repository-map illustration, workflow, principles, and footer | `app/app.vue` |
| Interactive behavior | 1 repository submission form: empty/invalid URL handling, request submission, API error display, and retry idempotency | `app/app.vue` |
| Tests | 1 Vitest spec file, 6 tests | `tests/app.spec.ts` |
| Global styling | 1 embedded style block with responsive and reduced-motion rules | `app/app.vue` |
| Runtime configuration | Public `apiBase`, default `http://localhost:8000`, overridable by `NUXT_PUBLIC_API_BASE` | `nuxt.config.ts`, root `README.md` |
| Static assets | `public/` is present; no additional route families or generated-data pipelines were found | `apps/web/public/` |

## Configuration and workflows

- Nuxt config: `nuxt.config.ts`; no Nuxt modules, middleware, server routes, or plugins are configured.
- Vitest uses `@nuxt/test-utils` with the Nuxt environment (`vitest.config.ts`).
- Package commands: `dev` → `nuxt dev`; `build` → `nuxt build`; `generate` → `nuxt generate`; `preview` → `nuxt preview`; `test` → `vitest run`; `postinstall` → `nuxt prepare`.
- Root workspace exposes `dev`, `build`, `generate`, `preview`, and `test` as stable forwarding scripts.
- No package-level CI workflow, container, or deployment consumer of Nuxt output was found in the repository. The web package has no `engines` declaration.
- Dependency preflight: root npm lockfile v3 matches the web manifest; no git/URL/file dependency sources were found. Lifecycle-bearing packages are the workspace's Nuxt postinstall and esbuild.

## Source baseline

- Baseline state: `pristine-baseline` (no source application or dependency repair was made).
- Source tree: Nuxt/Vue application before migration edits; `eval-plan.json` uses the finalized source baseline plan.
- Validation: standalone runtime validation, plan hash `5a177b9d96c4b84ade978bef8460c7262056f8714e579a0522b13bbade911057`; 6 tests and the production build passed.
- The original HTTP probe captured Nuxt's temporary “Starting Nuxt…” 503 response. This was a plan/readiness defect, not an application failure. A later source build and test run also passed; the source dev route was not recorded as a passing standalone assertion.
- Host Node was v22.18.0. Nuxt emitted an unsupported-version warning during the passing build. Next.js 16.5.1 declares Node `>=20.9.0`; this target does not require raising the current host runtime floor.

## Contract changes

| Contract | Source value | Target value | Why required | Alternatives considered | Validation evidence | Approval status |
| --- | --- | --- | --- | --- | --- | --- |
| Frontend framework and production dependencies | Nuxt 4 / Vue 3 / Vue Router 5 | Next.js 16 / React 19 | Explicitly requested full framework replacement | Keep Nuxt as primary; rejected because it would not complete the request | Target build and parity validation pending | approved change |
| API base configuration | Runtime public config, default `http://localhost:8000`, env `NUXT_PUBLIC_API_BASE` | Runtime server env `REPOLENS_API_BASE`, same default | Remove the Nuxt-specific configuration key; deployments must update the variable | Keep legacy alias; rejected by user | Target runtime validation pending | approved change |
| Node runtime | No declared `engines` floor; source build warns on Node v22.18.0 | Next.js requirement `>=20.9.0`; do not add a package runtime floor during this migration | Next.js framework requirement | Add a new `engines` declaration; unnecessary and would formalize a new contract | Registry metadata; validate on available Node v22.18.0 | preserved |
| Development/startup commands | Root and package `dev` run Nuxt dev server | Next.js dev server on port 3000 | Target framework must own local development | Keep Nuxt `dev` indefinitely; rejected for final Next-only state | Startup, rebuild, error reporting, recovery, and shutdown checks passed | approved change |
| Build output | Nuxt `.output` server build | Next.js `.next` build output | Native Next.js output is needed for Next build/startup | Adapt Next output directory; does not preserve Nuxt output contents or deployment contract | Production build and HTTP 200 startup probe passed | approved change |
| `generate` command | `nuxt generate` static generation | Removed; `build` creates the Next server build | Next static export could freeze request-time runtime configuration | Keep the old generator (would retain Nuxt); map to `next build` (changes semantics); static export (changes config semantics) | No repository consumer found; `generate` removed from scripts | approved change |
| Test command/provider | Vitest `vitest run`; 6 tests | Jest with React/jsdom; 6 tests | Preserve the stable `test` command and remove Vite/Vitest per user request | Keep Vitest, which requires Vite | All six tests passed under Jest; standalone validation passed | approved change |
