---
paths:
  - '**/*.md'
---

# Markdown

- A `markdown` template fence whose lines a script, eval, or test reads one by one (report, spec, changelog header) sits between `<!-- prettier-ignore-start -->` and `<!-- prettier-ignore-end -->` lines outside the fence, and its line patterns go in `tests/integration/skills/test_template_fences.py`.
- Verify: `pnpm run lint` and `pnpm test`.
