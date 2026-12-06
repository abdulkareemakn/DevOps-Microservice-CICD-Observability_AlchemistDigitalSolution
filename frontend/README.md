# Frontend

SolidJS 2 + Vite single-page dashboard for the Library Loan Management system.
It shows a summary of the library and lets you manage books, members, and loans.

## Local development

```bash
pnpm install
pnpm dev         
pnpm typecheck
pnpm build      
```

The app calls relative `/api/*`
URLs; Vite's dev server proxies them to `http://localhost:8000`, and Nginx
proxies them to the backend in production.

## Production

The Dockerfile builds the app in a Node Alpine stage and copies `dist/` into
an `nginx:alpine` runtime. This frontend container serves the static files;
the separate reverse-proxy container routes `/` to it and `/api/*` to the
backend. See the [root README](../README.md) for the full stack.

## Features

- Summary cards for books, members, active loans, and overdue loans
- Add/remove books and members
- Borrow an available book to a member with a 1–90 day period
- Return a book, with status badges for active, overdue, and returned loans
