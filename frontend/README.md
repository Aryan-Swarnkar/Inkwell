# Inkwell frontend

Next.js app for Inkwell, a calm real-time multiplayer drawing and guessing game.

## Commands

Run from `frontend/`:

```bash
npm run dev    # local dev server at http://localhost:3000
npm run lint   # ESLint
npm run build  # production build
```

## Design foundation

The sketchbook theme lives in `app/globals.css` (tokens and shadcn/ui mappings) and `app/layout.tsx` (fonts). The temporary `/design` page previews every token and base component. See `../context/ui-context.md` for the design rules.
