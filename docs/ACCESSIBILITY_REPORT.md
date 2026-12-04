# Accessibility report

## Automated
- Playwright + axe: `frontend/tests/a11y.spec.ts` (CI-ready via `npm run test:a11y` with a running UI).
- Semantic structure: skip link, `main`, tablist, live regions for narration status.

## Keyboard
| Action | Shortcut |
| --- | --- |
| Play / pause | `Alt+Space` |
| Next segment | `Alt+N` |
| Previous segment | `Alt+P` |
| Barge-in / stop | `Escape` |

Shortcuts avoid bare arrow/Insert bindings used by NVDA/JAWS.

## Manual checklist
- [ ] Keyboard-only image upload → listen → ask
- [ ] Keyboard-only webpage fixture narration
- [ ] Visible focus on all controls
- [ ] NVDA announces play status via `aria-live`
- [ ] `aria-current` on active segment
- [ ] Contrast of highlight vs background
- [ ] `prefers-reduced-motion` disables decorative motion
- [ ] Text zoom 200% keeps controls usable
- [ ] Local/cloud privacy toggle has accessible name

## Status
PWA shell, skip link, live regions, and non-clashing shortcuts shipped in v1. Full NVDA pass remains a demo gate item in [EVALUATION.md](EVALUATION.md).
