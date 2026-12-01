# Shared

Contracts shared between the backend and the frontend.

- `openapi.json` is the backend's OpenAPI document, exported from the FastAPI app.
- `frontend/src/lib/api/schema.gen.ts` holds the TypeScript types generated from it.

Both are generated. After changing a backend schema, run `npm run api:types` and commit both files.
`npm run check` runs `npm run api:check`, which fails when they are out of date.
