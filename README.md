# GNOME Shell Internals

A [MARP](https://marp.app/) slide deck describing the architecture of GNOME Shell on
RHEL and RHEL clones: services, components, extensions and Mutter; an X11 vs. Wayland
primer (and why X11/Motif are no more); and how logins work (GDM, PAM, D-Bus, PolicyKit).

Slides use a dark theme, one headline per slide, at most 8 bullets, and diagrams
illustrating how components relate.

## Layout

| Path | Purpose |
|------|---------|
| `slides/presentation.md` | The MARP deck |
| `slides/theme/dark.css` | Custom dark theme |
| `images/src/` | Diagram sources (Graphviz `.dot`) |
| `images/generated/` | Rendered diagrams (git-ignored) |
| `scripts/` | Python tooling that builds images |
| `dist/` | Built HTML/PDF (git-ignored) |
| `.venv/` | Python virtualenv (git-ignored) |

## Setup

Requires Python 3, Node.js, and Graphviz (`sudo dnf install graphviz`).

```bash
make setup     # venv + pip deps + marp-cli
make html      # render diagrams, build dist/index.html
make pdf       # build dist/presentation.pdf
make serve     # live preview
```

## Conventions

- Diagrams: add a `.dot` file in `images/src/`, reference `../images/generated/<name>.svg`.
- Keep slides to one headline and ≤ 8 bullets.

## Publishing (GitHub Pages)

`make pages` builds a self-contained site into `docs/` (the page, its images and a
`.nojekyll` marker). `docs/` is generated but committed, because Pages serves it from the
repository.

1. `make pages`, then commit `docs/`.
2. In the GitHub repository: Settings, Pages, Source "Deploy from a branch", branch `main`,
   folder `/docs`.
3. Re-run `make pages` and commit again whenever the slides change.

Speaker notes are embedded in the published page (press `p` for the presenter view), so
anything written in a `<!-- ... -->` note is public.
