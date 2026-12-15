# Third-party files in the Control UI

Copied unchanged from the npm registry on 2026-11-27, offline from then on (the
window loads nothing from the internet). Each package's own MIT license is in
its folder and must stay with the files.

| Folder | Package | Version | License | What was copied |
|---|---|---|---|---|
| `tabler/` | `@tabler/core` (https://github.com/tabler/tabler) | 1.7.5 | MIT, Copyright (c) 2018-2026 The Tabler Authors | the upstream dist/css/tabler.min.css only (no JavaScript). `LICENSE` is the repository's MIT text (the npm package has none of its own; the CSS header points to it) |
| `tabler-icons/` | `@tabler/icons` (https://github.com/tabler/tabler-icons) | 3.51.0 | MIT, Copyright (c) 2020-2026 Paweł Kuna | `LICENSE`; 27 icon shapes from `tabler-nodes-outline.json`, written into `../js/icons.js` |

Checks made when copying:

- npm integrity `@tabler/core@1.7.5`:
  `sha512-lqR2kfrxvH6q0fESm4ABJk3lhUJGQ/tBtiNi4oSCvDgMNljStTLpY38F+e5EtaUqufpbZq8MIxN94QK8cTApAA==`
  (matched the downloaded tarball).
- npm integrity `@tabler/icons@3.51.0`:
  `sha512-0pinvPZz7YeX+OSfxuEAbnEPWbocVXW5iU8h5lh41pYG8sZuQfpWECC980lxOT0clGIcNGn8xsBr+zKaRGdA/g==`
  (matched). 3.51.0 rather than the newest 3.53.0, which was three days old.
- SHA-256 of the copied `tabler/tabler.min.css`:
  `d1708c69e6b07a5a3138b8549bf64e00cd9d18c130b9b2ba2d9e294956f7c564`.
- `tabler.min.css` references only inline `data:` images; no fonts or other URLs
  are fetched. It is styled with the system font stack.

Not used on purpose: Tabler's JavaScript (the page's own small script does the
little it needs), and ApexCharts (Tabler's chart library, which has its own,
non-MIT license terms for some uses).

The page layout (vertical sidebar, page header, cards, tables, badges, modals)
follows Tabler's documented components and class names; the HTML and script
themselves are written for amber.
