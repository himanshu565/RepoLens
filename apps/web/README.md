# RepoLens web

The web app is built with Next.js App Router and React.

Run commands from the repository root:

```powershell
npm install
npm run dev
npm test
```

Create and serve the production build:

```powershell
npm run build
npm start
```

The app listens on `http://localhost:3000`. Its API base defaults to `http://localhost:8000`; set `REPOLENS_API_BASE` in the server environment to override it at runtime.
