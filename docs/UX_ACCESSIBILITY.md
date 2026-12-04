# UI/UX & Accessibility Specification

## Metaphor
Audiobook / teleprompter — primary action is listen, not chat.

## Tokens
- Background `#14171A`
- Text `#F5F1E8`
- Highlight `#E8A33D` (with non-color marker)
- Typography: Atkinson Hyperlegible (or system fallback), 18–20px in narration stage
- Visible focus always; respect `prefers-reduced-motion`

## Acceptance checklist
- Keyboard-only operation (`Alt+Space` play/pause, `Alt+N/P` next/prev, `Esc` barge-in)
- Accessible names on controls
- `aria-live` audio / job status
- Color never sole meaning carrier
- Zoom-safe layout / text scaling
- Local vs cloud privacy toggle explained in plain language
- Manual NVDA pass on Windows (see ACCESSIBILITY_REPORT.md)
