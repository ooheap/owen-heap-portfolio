# Owen Heap · Data Science Portfolio

Source for my portfolio site, built with [Quarto](https://quarto.org).

**Live site:** https://ooheap.github.io/owen-heap-portfolio

## Contents

| Path | What it is |
|---|---|
| `index.qmd`, `projects.qmd`, `about.qmd`, `resume.qmd` | Site pages |
| `posts/` | Project write-ups |
| `projects/` | Code and data behind some of the projects |
| `assets/` | Images, resume PDF, video and data files |
| `custom.scss` | Theme and layout styles |
| `_freeze/` | Saved code output, so the site builds without re-running every analysis |

## Building locally

```bash
quarto preview
```

Pushing to `main` runs `.github/workflows/deploy.yml`, which renders the site and publishes it to the `gh-pages` branch.

## Contact

- Email: ooheap@gmail.com
- GitHub: [@ooheap](https://github.com/ooheap)
- LinkedIn: [owen-heap-574a572b6](https://www.linkedin.com/in/owen-heap-574a572b6/)
