# Frontend Changes: Dark/Light Theme Toggle

## Summary
Added a button in the top-right corner that switches between dark and light themes. Dark is still the default. Every theme color is a CSS custom property. A `data-theme` attribute on `<html>` picks the set of values. The chosen theme is saved in `localStorage`.

## `frontend/index.html`
- Added `<button id="themeToggle" class="theme-toggle">`, fixed to the top-right. It holds two inline SVG icons, a sun and a moon, marked `aria-hidden`. The button has an `aria-label` and a `title` that say what it will do ("Switch to light theme" / "Switch to dark theme").
- Added a small inline script in `<head>` that applies the saved theme before the page first paints, so the wrong theme never flashes.
- Bumped the cache-busting versions: `style.css?v=12`, `script.js?v=11`.

## `frontend/style.css`
- **New variables** in `:root` (dark): `--code-bg`, `--welcome-shadow`, `--error-text`, `--success-text`, `--toggle-shadow`, plus `color-scheme: dark`.
- **Light theme block** `[data-theme="light"]` overrides every variable:
  - Background `#ffffff`, surface `#f1f5f9`, surface-hover `#e2e8f0`, border `#cbd5e1`.
  - Text: primary `#0f172a` (~17:1 contrast on white), secondary `#475569` (~7.6:1 on white, ~6.9:1 on the surface color).
  - Primary `#2563eb` (~5.2:1 on white). Darker error and success colors (`#b91c1c` / `#15803d`) keep enough contrast on a light background.
  - Lighter shadows and code background, plus `color-scheme: light` so native controls and scrollbars match.
- **Replaced hard-coded colors** with variables: the code/pre background, the welcome-message shadow, and the error/success text colors.
- **Bug fix:** the blockquote border used `var(--primary)`, which doesn't exist. It now uses `var(--primary-color)`.
- **Toggle button styles:** a 44×44 circular button using surface, border and shadow tokens, with a hover lift, an active press, and a `:focus-visible` focus ring.
- **Icon animation:** the sun and moon cross-fade with a rotate-and-scale transition. Dark mode shows the sun (switch to light); light mode shows the moon.
- **Smooth theme transition:** a `html.theme-transitioning` class fades background, text, border and shadow colors over 0.3s. It is applied only during a switch, so it doesn't clash with the existing hover/transform transitions.
- `prefers-reduced-motion: reduce` turns off the toggle and theme animations.

## `frontend/script.js`
- `getCurrentTheme()`, `setTheme(theme)`, `updateThemeToggleLabel()` and `setupThemeToggle()`.
- On click, the theme flips, `data-theme` is set on `document.documentElement`, the choice is saved to `localStorage`, and the button label updates. The transition class is removed after about 350ms.
- Keyboard access comes from the native `<button>`: it is reachable with Tab and activates with Enter or Space.

## Verification
- Tested in a browser: the toggle switched to light with Enter and back with Space, `aria-label`/`title` updated, and the theme was still applied after a reload. Checked messages, markdown (blockquote, inline code), sources, sidebar, input and send button in both themes.
