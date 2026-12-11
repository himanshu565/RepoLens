# Migration plan

Source and target paths are the same package: `apps/web`. The migration covered the sole public route and its form behavior; the backend and ingestion worker are unchanged.

| ID | Work item | Source evidence | Target design | Dependencies | Validation | Status |
| --- | --- | --- | --- | --- | --- | --- |
| M1 | Establish baseline and contract inventory | `app/app.vue`, `tests/app.spec.ts`, Nuxt configuration and package scripts | Preserve baseline evidence, record all behavior and command/output contracts | None | Source standalone plan: tests, build, dev readiness | done |
| M2 | Add Next.js and React without removing Nuxt | `apps/web/package.json`; official Next.js App Router structure and runtime requirements | Added Next 16.5.1, React 19.3.1, App Router files, and parallel scripts in the same package | M1 | Next production build passed | done |
| M3 | Migrate the landing route and styling | One `/` route and one embedded style block in `app/app.vue` | `app/page.tsx`, `app/layout.tsx`, and `app/globals.css` preserve all visible sections, responsive rules, and accessibility behavior | M2 | Production route returned 200; browser accessibility snapshot confirmed all sections | done |
| M4 | Migrate interactive repository submission | Six source tests cover validation, success, API errors, and idempotent retry | React Client Component manages state/events; server page supplies runtime API base | M2, M3 | 6/6 React form tests passed | done |
| M5 | Validate target while source remains available | Source tests/build initially passed; original direct Nuxt HTTP probe saw transient 503 | Ran independent target standalone plan before removing Nuxt; validated Next build, tests, production route, and runtime config | M2–M4 | Target standalone result hash `596c0a4678af3773f85594f6477d060361ee83b5d4331e5dc15e06bba11619fa`; 4/4 checks passed | done |
| M6 | Review target and contract changes | Stable commands included `dev`, `build`, `generate`, `preview`, and `test`; API env was `NUXT_PUBLIC_API_BASE` | User approved Next-only cutover, removal of Nuxt scripts, and rename to `REPOLENS_API_BASE` | M5 | User explicitly selected `REPOLENS_API_BASE` and requested deletion of all Vue/Nuxt code and dependencies | done |
| M7 | Cut over to Next-only | Nuxt was the source framework | Switch root/package commands to Next; remove Nuxt/Vue dependencies, configs, tests, and source; remove Vite/Vitest and stale generated artifacts | M6 | Standalone validation passed 5/5: clean install, 6 Jest tests, typecheck, build, production HTTP 200, and runtime API configuration | done |

## Contract changes

| Contract | Source value | Target value | Why required | Alternatives considered | Validation evidence | Approval status |
| --- | --- | --- | --- | --- | --- | --- |
| Framework / production dependencies | Nuxt 4 / Vue 3 / Vue Router 5 | Next.js 16.5.1 / React 19.3.1 | Explicit target requested by user | Preserve Nuxt as primary; would fail the requested full migration | Target build, parity tests, runtime validation; user explicitly requested Nuxt/Vue removal | approved change |
| API base runtime configuration | `NUXT_PUBLIC_API_BASE`, default `http://localhost:8000` | `REPOLENS_API_BASE`, same default, read at request time | Remove Nuxt-specific configuration and retain runtime behavior | Keep a compatibility alias; user selected complete removal | Target standalone probe rendered custom runtime value | approved change |
| Runtime floor | No `engines` entry; source build warns on v22.18.0 | Next.js requires Node `>=20.9.0`; package floor remains undeclared | Next target needs no runtime raise | Add a declared minimum; not required | Registry engine metadata and target validation on Node v22.18.0 | preserved |
| Stable development command | `dev` starts Nuxt watch server | `dev` starts Next watch server on port 3000 | Next must own normal development after cutover | Keep Nuxt dev; conflicts with the user's Next-only request | Next dev startup, rebuild, error reporting, recovery, and shutdown checks passed | approved change |
| Build output contract | Nuxt `.output` | Next `.next` | Next native production build is required | Custom directory would not preserve Nuxt output format | Production build and HTTP 200 startup probe passed | approved change |
| `generate` contract | `nuxt generate` emits static output | Removed; `build` creates the Next server build | No Next command preserves both Nuxt static output and request-time API configuration | Keep Nuxt or alias `generate` to `build`; user requested removal of Nuxt-specific scripts | No repository consumer found; scripts and docs checked | approved change |
| Test command/provider | `test` runs Vitest in Nuxt environment; 6 tests | `test` runs Jest with React/jsdom; 6 tests | Preserve the stable `test` command while removing Vite/Vitest from the frontend dependency graph per user request | Keep Vitest, which requires Vite | All six React scenarios passed under Jest; runtime validation passed | approved change |

## Target documentation

- [Next.js App Router project structure](https://nextjs.org/docs/app/getting-started/project-structure)
- [Next.js Server and Client Components](https://nextjs.org/docs/app/getting-started/server-and-client-components)
- [Next.js environment variables](https://nextjs.org/docs/app/guides/environment-variables)

No curated Nuxt-to-Next guide was available. The completed target uses official Next.js App Router conventions.
