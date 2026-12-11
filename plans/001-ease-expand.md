# 001 — Ease the expand and collapse

- **Status**: TODO
- **Commit**: unavailable
- **Severity**: MEDIUM
- **Category**: Interruptibility
- **Estimated scope**: 1 file, small

## Problem

Expanding the widget removes `.more` with `display: none`, so the extra controls pop in and out. `display` cannot be interrupted mid-way: a second click restarts from nothing. The window resize in `set_screen` stays instant; only the panel contents should fade.

```css
/* preview.html:31 — current */
body.compact .more { display: none; }
```

```javascript
/* preview.html:559 — current */
function applySize(next) {
  expanded = next;
  document.body.classList.toggle("compact", !next);
  const button = document.getElementById("expand");
  button.setAttribute("aria-expanded", next ? "true" : "false");
  button.setAttribute("aria-label", next ? "Recolher" : "Expandir");
  const api = bridge();
  if (api && !document.body.classList.contains("needs-login")) api.set_screen(next ? "full" : "widget");
}
```

## Target

Keep `display: none` only after the fade-out finishes. Fade with a transition, not keyframes, so a second click retargets from the current opacity.

```css
/* target */
.more { transition: opacity 160ms var(--ease-out); }
body.compact .more { opacity: 0; pointer-events: none; }
body.is-collapsed .more { display: none; }
```

`--ease-out` is already `cubic-bezier(0.23, 1, 0.32, 1)` on `:root` in `preview.html`. 160ms is inside the 100–160ms press budget. Do not use `ease-in`.

## Repo conventions to follow

- Easing token: `--ease-out: cubic-bezier(0.23, 1, 0.32, 1)` on `:root`.
- Exemplar: `preview.html` button rule `transition: transform 160ms var(--ease-out)`.

## Steps

1. In `preview.html`, change `body.compact .more { display: none; }` so `.compact` only sets `opacity: 0` and `pointer-events: none`. Add `transition: opacity 160ms var(--ease-out)` on `.more`.
2. Add `body.is-collapsed .more { display: none; }`.
3. In `applySize`, when `next` is true: remove `is-collapsed`, then remove `compact`, then call `set_screen("full")`. Clear any pending collapse timer.
4. When `next` is false: add `compact` immediately (opacity fades), call `set_screen("widget")` immediately so the window matches, and after 160ms add `is-collapsed`. Store the timer id on a `let` and clear it if `applySize(true)` runs before it fires.
5. On load, if the body starts with `compact`, also add `is-collapsed` so the hidden block does not sit in the tree during the first paint.

## Boundaries

- Do NOT change `set_screen` sizes in `app.py`.
- Do NOT animate the native window resize.
- Do NOT add dependencies.
- If `applySize` no longer matches the excerpt, STOP.

## Verification

- **Mechanical**: open `preview.html` and confirm `.more` is `display: none` only while `is-collapsed` is present.
- **Feel check**: click Expandir, then Recolher, then Expandir again before 160ms. The fade must reverse from the current opacity, not jump to 0 and replay. At 10% animation speed the opacity moves once. With `prefers-reduced-motion: reduce`, the panel still appears and disappears, with no opacity tween (add the `.more` transition to the existing reduce block).
- **Done when**: spamming the chevron never leaves the panel visible inside the short window, and never leaves it invisible inside the tall window.
