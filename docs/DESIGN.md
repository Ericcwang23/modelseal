# ModelSeal Design Specification

## Design Philosophy

ModelSeal is a forensic tool, not a toy. The visual language communicates:
precision, authority, and clarity. Every pixel should feel like it belongs
in a lab instrument — not a consumer app.

## Visual Language: Dark Neo-Brutalism

### Core Principles

1. **Hard edges, no blur** — borders are solid, shadows are offset (no Gaussian blur)
2. **Limited palette** — one accent color (cyan), one background (deep ink), done
3. **Monospace for data** — all numbers, IDs, and technical text use mono font
4. **Physical buttons** — press animation = translate down-right, shadow shrinks
5. **No decorative gradients** — only subtle radial tints in background corners

### Color System

Colors are NOT hardcoded in CSS. They live in `modelseal/themes/*.json` and are
injected at runtime via the `/api/theme` endpoint as CSS custom properties.

**To change the entire app's color scheme:**
1. Edit a JSON file in `modelseal/themes/`
2. Restart the sidecar
3. Done — no CSS changes needed

**default.json** (deep cyber-teal):
- Background: #0a0e14 (deep blue-black)
- Accent: #00d9ff (electric cyan)
- Card: #161e2a (elevated dark)
- Success: #00ff9f, Warning: #ffb800, Error: #ff3b5c

**crimson.json** (dark forensic red):
- Background: #0e0a0a
- Accent: #ff4757
- For users who prefer a "bloodhound" aesthetic

### Typography

- **Sans**: Geist (primary), Inter (fallback), system fonts (last resort)
- **Mono**: Geist Mono (primary), JetBrains Mono (fallback)
- Base size: 13px
- Letter spacing: -0.005em (slight tightening for screen readability)
- Numeric data: `font-variant-numeric: tabular-nums` for column alignment

### Component Rules

**Buttons** — only 3 variants, no exceptions:
| Type | Background | Shadow | Use Case |
|------|-----------|--------|----------|
| primary | accent color | 5px offset | Main action (Run Audit) |
| secondary | accent-2 color | 3px offset | Secondary action |
| ghost | transparent | 3px offset | Tertiary/cancel |

Button physics (ALL buttons):
- hover: translate(-2px, -2px), shadow grows to 8px
- active: translate(+2px, +2px), shadow shrinks to 1px
- disabled: opacity 0.4, shadow-sm, no cursor

**Cards** — one style only:
- Background: var(--card)
- Border: 2.5px solid var(--border)
- Shadow: 5px 5px 0 var(--border)
- Radius: 10px

**Inputs** — one style only:
- Background: var(--card)
- Border: 2.5px solid var(--border), focus -> var(--cyan)
- Radius: 6px

### Layout

Fixed grid, no flexbox wizardry for the main layout:
```
grid-template-rows: 56px auto 1fr 28px
```
- Header: 56px (brand + title)
- Config bar: auto height (inputs + run button)
- Main: 1fr (two-column: probe matrix | result panel)
- Footer: 28px (status bar)

### Probe Matrix Display

The 40-cell grid is the visual centerpiece:
- 10 rows (probe types) x 4 columns (languages)
- Each cell shows: sample count + top answer
- Cell border color indicates JSD status:
  - Default: var(--border)
  - Match (JSD <= threshold): var(--ok)
  - Mismatch (JSD > threshold): var(--err)

### Verdict Display

Three states, each with a distinct color:
- MATCH (genuine): var(--ok) — green
- MISMATCH (suspicious): var(--err) — red
- INCONCLUSIVE: var(--warn) — amber

Verdict text is large (28px), mono, bold — it should be readable from across the room.

## What NOT to Do

1. Do NOT use CSS frameworks (Tailwind, Bootstrap, etc.)
2. Do NOT use styled-components or CSS-in-JS
3. Do NOT add animations beyond the button press physics
4. Do NOT use box-shadow with blur (only hard offset shadows)
5. Do NOT hardcode colors in components — always use CSS variables
6. Do NOT use emoji or decorative icons in the UI
7. Do NOT round corners beyond the defined radius scale

## File Structure

```
styles.css           — all structural CSS + default theme tokens
themes/default.json  — default color scheme (runtime-injected)
themes/crimson.json  — alternate color scheme
```

The CSS file defines structure (layout, spacing, typography).
The JSON files define color (palette, shadows, fonts).
These are separate concerns — never mix them.
