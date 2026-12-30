# Production Perplexity frontend

Use Node.js 24 LTS and pnpm 10. Start the local MySQL and Mailpit services using the repository's Compose file. Copy `infra/.env.dev.example` to `infra/.env.dev` and `backend/.env.example` to `backend/.env` for a fresh setup. Fill the backend's JWT and OAuth secrets, and provide development values for Google's client ID and secret. The email and password flow runs independently of Google.

From the repository root:

```sh
docker compose -f infra/docker-compose.dev.yml up -d
cd backend
uv sync --frozen --python 3.12
uv run --frozen alembic upgrade head
uv run --frozen uvicorn app.main:app --port 8000
```

In a second terminal, from the repository root:

```sh
cd frontend
pnpm install --frozen-lockfile
pnpm dev
```

Open [http://localhost:5173](http://localhost:5173). Vite proxies `/api` to `127.0.0.1:8000`. Copy `.env.example` to `.env.local` to change the API URL or proxy target. For a direct API URL, use the same hostname for both local services and add the frontend origin to the backend's `ALLOWED_CORS_ORIGINS`. Set `FRONTEND_BASE_URL` to the browser origin so emailed links open the frontend. Production SPA hosting needs to serve `index.html` for client routes and route `/api/v1` to the backend when using the default relative API URL.

## Browser smoke test

1. Open the frontend and create an account using a fresh address.
2. Find the verification email in [Mailpit](http://localhost:8025), open its link, and choose **Verify email**.
3. Continue to sign in, enter the account credentials, and confirm the workspace shows the verified email.
4. Reload the workspace. The session check should finish and return you to the workspace.
5. Open the account menu and choose **Sign out**. Reload and confirm the sign-in screen is still shown.
6. For the password reset flow, choose **Forgot password?**, open the Mailpit reset link, set a new password, and sign in with it.

Run `pnpm lint`, `pnpm typecheck`, `pnpm test`, and `pnpm build` from `frontend/`.

## Updating API types

After changing a backend route or schema, export the OpenAPI contract and regenerate the frontend types from the repository root.

```sh
(cd backend && uv run --frozen python -m scripts.export_openapi)
(cd frontend && pnpm generate:api)
```

Commit `src/types/openapi.generated.ts` with the backend change. Frontend CI regenerates the file and checks for drift.
