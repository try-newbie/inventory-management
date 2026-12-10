---
name: vue-saas-redesign
description: Redesign a Vue 3 application's UI into a modern SaaS-style interface with a vertical navigation sidebar on the left in place of a top nav bar, a consistent spacing scale, design tokens, and a polished professional look, while keeping the app's own colours and all existing behaviour. Use this skill whenever the user asks to redesign, modernise, restyle, refresh or polish the UI or layout of a Vue app, wants a sidebar or left navigation, says the app looks dated or inconsistent, asks for a "SaaS", "dashboard" or "admin panel" look, or wants spacing and visual consistency cleaned up across pages, even if they do not use the word "redesign".
---

# Vue SaaS Redesign

Turn a Vue 3 app with a top navigation bar into a sidebar-based SaaS layout: navigation down the left, a slim header above the content, and pages that share one spacing and type system.

This is a restructuring of the app's shell and shared styles. It is not a rewrite. The pages keep doing exactly what they did; they just sit in a better frame and stop disagreeing with each other about padding.

## What "done" looks like

- A fixed vertical sidebar on the left holds the brand and the primary navigation. The old top nav is gone.
- The sidebar collapses to an icons-only rail: by the user's choice on wide screens, and automatically on smaller ones.
- A slim top header inside the content area holds whatever global controls the old nav carried besides links (filters, language switcher, profile menu, search).
- Every colour, spacing value, radius and shadow in shared styles comes from a small set of CSS variables.
- Pages look like they belong to the same product: same page header, same card padding, same gaps.
- Nothing that worked before is broken: every route, link, filter, modal, translation and API call behaves as it did.

## Before you change anything

Skipping this step is how redesigns break apps. Spend the time.

1. **Read the project's own rules.** Look for `CLAUDE.md` files (root and per-folder), a README design section, and any design-system notes. These outrank this skill. Typical rules that matter here: a mandated colour palette, "no emojis in UI", required component style (Options vs Composition API, `<script setup>` or not), and whether `.vue` edits have to be delegated to a particular subagent. If the project says `.vue` changes go through a specific agent, do the work through that agent and pass it this skill's guidance.

2. **Map the shell.** Find the root component (usually `src/App.vue`), the router setup, and the layout markup. Write down for yourself:
   - every nav link: its route, its label, and whether the label is translated (for example `t('nav.orders')`) or hardcoded;
   - every non-link control living in or next to the nav;
   - how the active link is marked (`router-link-active`, a manual `:class`, etc.);
   - where the `<router-view>` sits and what wraps it.

3. **Map the shared styles.** Find where global CSS lives (often an unscoped `<style>` in `App.vue`, or `src/assets/*.css`). List the shared classes pages rely on (`.card`, `.stats-grid`, `.page-header`, table styles, badges). Grep the views for those class names so you know what depends on them. Renaming a shared class means touching every page; restyling it in place does not.

4. **Collect the palette.** Grep the styles for colour values and count how often each appears. The few that dominate are the app's real palette. Note the status colours (success, warning, danger, info) separately. If the project documents its palette, use that and treat the grep as confirmation.

5. **Look at the running app** if a dev server and a browser tool are available. Open each route and take a screenshot before you start. These are your "before" reference, and they are the only way to notice later that a page regressed.

6. **Check the working tree.** If there are uncommitted changes, or someone else is mid-edit on the shell files, say so and agree how to proceed before editing. Suggest a separate branch: a redesign touches the root component and is much easier to review, or abandon, on its own branch.

## Design tokens

Define the tokens once, at `:root`, in the global stylesheet. Build them from the palette you collected, not from a palette of your own. The point of the redesign is structure and consistency; an app that changes colour as well is a different, larger request, and one the user did not make.

Use this shape, substituting the app's colours:

```css
:root {
  /* Colour: taken from the app's existing palette */
  --color-bg: #f8fafc;            /* page background */
  --color-surface: #ffffff;       /* cards, header */
  --color-border: #e2e8f0;
  --color-text: #0f172a;          /* headings, primary text */
  --color-text-muted: #64748b;    /* labels, secondary text */
  --color-accent: #3b82f6;        /* active nav item, primary buttons, focus ring */
  --color-sidebar-bg: #0f172a;
  --color-sidebar-text: #cbd5e1;
  --color-sidebar-text-active: #ffffff;
  --color-sidebar-active-bg: rgba(255, 255, 255, 0.08);

  /* Spacing: one scale, used everywhere */
  --space-1: 0.25rem;
  --space-2: 0.5rem;
  --space-3: 0.75rem;
  --space-4: 1rem;
  --space-6: 1.5rem;
  --space-8: 2rem;

  /* Shape and depth */
  --radius-sm: 6px;
  --radius-md: 10px;
  --shadow-sm: 0 1px 2px rgba(15, 23, 42, 0.06);

  /* Layout */
  --sidebar-width: 248px;
  --sidebar-width-collapsed: 72px;
  --header-height: 60px;
  --content-max-width: 1440px;
}
```

Notes on choosing values:

- **Sidebar colour.** Use the app's darkest neutral for a dark sidebar. If the app has no dark neutral, or its rules call for a light UI throughout, use the surface colour with a right border instead. Either is a legitimate SaaS look; pick the one that fits the palette.
- **Accent.** Use the colour the app already uses for links, primary buttons or active states. Do not introduce a new hue.
- **Contrast.** Sidebar text on the sidebar background, and muted text on the page background, should reach 4.5:1. If the app's own muted colour fails on a dark sidebar, lighten it for the sidebar token only.
- **Existing values.** If the app already uses 10px radii and 1.25rem card padding everywhere, keep those numbers as the token values. Consistency with what is there beats matching the numbers above.

## The layout

Restructure the root component's template to this skeleton, keeping the app's own components and bindings:

```html
<div class="app-shell">
  <aside class="sidebar" aria-label="Primary">
    <div class="sidebar-brand">...</div>
    <nav class="sidebar-nav">
      <router-link ...>
        <span class="nav-icon" aria-hidden="true">...</span>
        <span class="nav-label">...</span>
      </router-link>
    </nav>
    <div class="sidebar-footer">...</div>
  </aside>

  <div class="app-main">
    <header class="app-header">...</header>
    <main class="app-content">
      <router-view />
    </main>
  </div>
</div>
```

```css
.app-shell { display: grid; grid-template-columns: var(--sidebar-width) minmax(0, 1fr); min-height: 100vh; transition: grid-template-columns 0.2s ease; }
.app-shell.sidebar-collapsed { grid-template-columns: var(--sidebar-width-collapsed) minmax(0, 1fr); }
.sidebar { position: sticky; top: 0; height: 100vh; overflow-y: auto; display: flex; flex-direction: column; }
.app-main { display: flex; flex-direction: column; min-width: 0; }
.app-header { position: sticky; top: 0; z-index: 10; height: var(--header-height); }
.app-content { padding: var(--space-6) var(--space-8); max-width: var(--content-max-width); width: 100%; }
```

`minmax(0, 1fr)` and `min-width: 0` matter: without them a wide table inside the content pushes the whole grid wider than the viewport instead of scrolling inside its container.

### Sidebar

- **Move every existing nav link across**, in the same order, with the same route and the same label expression. If a label was translated, keep the translation call. If one was hardcoded while its siblings were translated, mention it to the user as a pre-existing inconsistency; fix it only if that is a one-line change in a locale file that already exists.
- **Keep the app's active-state logic.** If links used `:class="{ active: $route.path === '/x' }"`, keep that and restyle `.active`. Swapping to a different mechanism can change which link lights up on nested routes.
- **Active item:** a tinted background plus the brighter text colour, with a 3px accent bar on the left edge. Do not rely on colour alone to mark the current page; also set `aria-current="page"` if the router does not already.
- **Icons:** every link needs one, because the collapsed sidebar shows nothing else. Use small inline SVGs, 18 to 20px, `stroke="currentColor"`, simple outline shapes (grid for a dashboard, box for inventory, list for orders, chart line for forecasts, and so on). Do not add an icon library; a dependency for a handful of icons is not worth the install and review cost, and many projects forbid new packages. Never use emoji as icons. Give each link a distinct shape: in icons-only mode two links with the same glyph are indistinguishable.
- **Grouping:** if there are more than about seven links, group them under small uppercase section labels. With fewer, a single list is cleaner.
- **Footer:** the bottom of the sidebar is the natural home for a profile menu or version label if the old nav had one and the header is getting crowded.

### Header

Move the old nav's non-link controls here. Global filter bars usually belong directly under the header or as its second row, not in the sidebar: they are wide and horizontal. Keep the components themselves untouched; only their container changes. If a control's dropdown was positioned relative to the old nav, check it still opens in the right place.

If the old nav carried nothing but links, keep the header anyway but make it slim: it gives the page a title area and a place for the mobile menu button.

### Collapsible sidebar

The sidebar has two states: expanded (icon and label) and collapsed (an icons-only rail at `--sidebar-width-collapsed`). Collapsing gives the content area back roughly 175px, which is what makes wide tables usable on a laptop.

**The toggle**

- Put a collapse button in the sidebar, at the bottom of the footer or beside the brand. It stays visible in both states, so a collapsed sidebar can always be reopened.
- It is a real `<button>` with `aria-expanded` reflecting the state, `aria-controls` pointing at the sidebar, and a translated `aria-label` that says what pressing it will do ("Collapse sidebar" / "Expand sidebar"). Its icon is a chevron that flips direction.
- Hold the state in a `ref` in the root component and bind a `sidebar-collapsed` class on the shell.

**The collapsed state**

- Hide the labels, section headings and brand wordmark; keep the icons and a compact brand mark. Hide labels with `display: none` or a visually-hidden class, not by letting them overflow: clipped text still gets read out and can still be tabbed into.
- Centre the icons in the rail and keep the active-item treatment (tint and accent bar) visible.
- Each link needs an accessible name once its label is hidden. Set `aria-label` to the same translated label, and add a `title` so mouse users get a tooltip on hover.
- Anything in the sidebar footer that needs width (a profile block with name and role) reduces to its avatar or icon.

**When it collapses**

| Viewport | Default state | Toggle |
| --- | --- | --- |
| 1280px and up | Expanded | User can collapse |
| 768 to 1279px | Collapsed (icons only) | User can expand; the expanded sidebar overlays the content instead of pushing it, so the page does not reflow on a cramped screen |
| Below 768px | Hidden; opens as a full-width-label drawer from a menu button in the header | Drawer closes on route change, on Escape, and on a click of the backdrop behind it |

- Drive the automatic default with `window.matchMedia` and listen for changes, so resizing or rotating the device updates the state. Remove the listener in `onBeforeUnmount`.
- **Remember the user's choice.** Save an explicit toggle to `localStorage` and restore it on load, so the sidebar does not spring open on every visit. The saved choice applies only on wide screens; on smaller screens always start collapsed, because a remembered "expanded" would cover the content on a screen that cannot afford it. Wrap `localStorage` access in try/catch: it throws in some private-browsing modes.
- Animate the width with a short transition (about 0.2s), and disable it under `@media (prefers-reduced-motion: reduce)`.
- The drawer on phones always shows labels. Icons-only is for screens that have room for a rail but not a full sidebar; on a phone a rail wastes a fifth of the width.

## Bringing the pages in line

With the shell in place, make the pages consistent. Work on shared classes first, since one edit there fixes every page.

1. **Replace literals with tokens in the global stylesheet.** Colours, paddings, gaps, radii, shadows. Where the same concept appears with several near-identical values (cards with 1rem, 1.25rem and 20px padding), pick one token and use it.
2. **Page header.** Every page should open the same way: title, optional one-line description, optional actions aligned right, then a fixed gap before content. Fix this in the shared `.page-header` class, not page by page.
3. **Vertical rhythm.** One gap between stacked sections (`--space-6`), one between cards in a grid (`--space-4` or `--space-6`). Remove one-off margins in views that fight the shared values.
4. **Cards and tables.** Same border, radius and padding everywhere. Tables get a consistent header style and row height, and scroll horizontally inside their container on narrow screens.
5. **Scoped styles in views.** Replace hardcoded colours and spacing with tokens where it is a direct substitution. Leave component-specific layout alone. Do not restructure a page's markup to make it prettier; the user asked for a new shell and consistency, and markup changes are where behaviour gets broken.
6. **Focus states.** Give links, buttons and inputs a visible `:focus-visible` ring using the accent colour. Sidebar links need one that shows against the sidebar background.

Leave charts, data formatting, component logic, API calls and routing alone. If you notice a bug or an inconsistency outside the visual layer, report it at the end instead of fixing it in passing.

## Constraints

- **No new dependencies** unless the user asks. No UI kit, no CSS framework, no icon package. Everything here is achievable with the CSS the app already ships.
- **Do not rename shared classes** unless you update every usage in the same change. Prefer restyling in place.
- **Keep component conventions.** Match the API style and file structure the project already uses.
- **Keep translations complete.** Any new visible text (a "Menu" button label, section headings in the sidebar) needs a key in every locale file the app has.
- **Comment the non-obvious.** A short note on why `min-width: 0` is there, or why a z-index has the value it has, saves the next person an hour.

## Verify

Do not report the redesign as finished on the strength of the code alone. Layout bugs are invisible in a diff.

1. Run the app and open **every route**. Compare against the "before" screenshots: all content present, nothing clipped, nothing overlapping the sidebar.
2. Click **every sidebar link** and confirm the right page loads and the right item is marked active, including on a direct page load of a deep URL.
3. Exercise the **moved controls**: change a filter and confirm data updates, open each dropdown and modal, switch language if the app has one.
4. Check **three widths**: about 1440, 900 and 375 pixels. At 1440 the sidebar starts expanded; at 900 it starts as the icons-only rail; at 375 it is hidden behind the menu button. On the narrow one, open and close the drawer, and navigate from it.
5. Exercise the **collapse toggle**: collapse and expand at 1440 and confirm the content area resizes without anything overflowing; hover a collapsed icon and confirm the tooltip; reload and confirm the chosen state is remembered; confirm the active item is still identifiable when collapsed.
6. Tab through the sidebar with the **keyboard**, in both states, and confirm focus is visible and the toggle works with Enter and Space.
7. Check the browser **console** for new errors or framework warnings.
8. Run the project's existing **tests and build**, if any.

If you cannot run a browser, say so plainly in the report and list what was therefore not checked.

## Report

Finish with a short summary for the user:

- what changed structurally (shell, header, tokens) and which files were touched;
- where each old nav control now lives;
- what you verified and how, and what you could not verify;
- anything you noticed but deliberately left alone, such as pre-existing bugs or pages whose markup would need real rework to look right.
