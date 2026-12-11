# 002 — Tint the mode color instead of snapping it

- **Status**: TODO
- **Commit**: unavailable
- **Severity**: LOW
- **Category**: Easing & duration
- **Estimated scope**: 1 file, small

## Problem

Changing mode replaces `--accent` in one frame, so the selected chip, the LED, and the slider jump from vent cyan to coil orange.

```javascript
/* preview.html:398 — current */
widget.style.setProperty("--accent", state.power ? (ACCENTS[state.mode] || ACCENTS.cool) : "#8b95a3");
```

## Target

Register `--accent` so the browser can interpolate it. Color changes use `ease`, 150ms.

```css
/* target, in preview.html */
@property --accent {
  syntax: "<color>";
  inherits: true;
  initial-value: #3aa0d8;
}
.widget { transition: --accent 150ms ease; }
```

Leave the `setProperty` call as it is. Do not use `ease-in`. Do not add a second accent variable.

## Repo conventions to follow

- Colors already live on `:root` as `--accent`.
- Motion that is not a color uses `--ease-out`. This change is a color, so the catalog value is the built-in `ease`.

## Steps

1. Add the `@property --accent` block above `:root` in `preview.html`. `initial-value` must be `#3aa0d8`.
2. Add `transition: --accent 150ms ease` to the `.widget` rule.
3. Inside the existing `@media (prefers-reduced-motion: reduce)` block, add `.widget { transition: none; }`.

## Boundaries

- Do NOT change `ACCENTS` in the script.
- Do NOT transition `all`.
- If `@property` is already present, STOP.

## Verification

- **Mechanical**: computed style of `.widget` includes `transition-property: --accent`.
- **Feel check**: click Quente, then Frio. The chip and the LED number shift color over a short beat, not a cut. At 10% speed the color moves continuously. With reduced motion, the color changes on the same frame as the click.
- **Done when**: heat and cool no longer cut, and reduced motion still cuts.
