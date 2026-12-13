# ADR 0006: the "ledger" design system

Status: accepted

## Context
The first UI was decorative: animated wallpaper, translucent glass cards, two display faces and
radius-morphing buttons. It looked busy, text sat on moving backgrounds, and the seven circle tabs
were icon-only at the top of the page, far from a thumb.

## Decision
The app is a ledger: money first, everything else quiet.

- **Surfaces**: white, ruled (`divide-y`), almost flat. Lists are one page with rows, not a stack of cards.
- **One bold element per screen**: the indigo banknote panel (`.note`). On Today it carries the balance and the "settle" action.
- **Sky blue and pink.** Navy ink and a sky-blue brand (primary buttons, links, today; navy text on the sky fills, deep sky `#0369a1` for text on white) carry the interface; pink is the single accent for the one primary action per screen (new expense, welcome call to action, unread badge, active-tab marker); deep rose also marks errors and money owed. Success is mint, a warning is amber; all text pairs are >= 4.5:1.
- **Type**: Vazirmatn only, weights 400/600/800. No Latin display face, so digits and letters never mismatch.
- **Navigation**: labelled tabs. A fixed bottom bar on phones, a segmented bar from `sm`. The primary action
  ("هزینه‌ی جدید") is an extended button above the bar, not an icon.
- **Motion**: only in answer to a tap (sheet slide, press). No ambient animation; `prefers-reduced-motion` is respected.
- **Layering**: component classes live in `@layer components`, so Tailwind utilities (`aria-pressed:bg-ink`)
  always win. The old unlayered `.glass` silently overrode them and blanked selected chips.

## Consequences
- Fewer decisions per component: one radius scale (`xl`, `2xl`, `3xl`), one surface, one focus ring.
- Screens read faster and print/screenshot cleanly; the demo images and tour were regenerated.
- The 3D/animated looks are intentionally gone; do not reintroduce them.
