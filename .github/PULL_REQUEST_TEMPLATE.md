## Summary

<!-- Describe what this PR changes and why. -->

## Affected Component

- [ ] `video-style-blueprint`
- [ ] `video-recreator`
- [ ] Documentation / repository configuration

## Verification

- [ ] `python -m py_compile video-style-blueprint/scripts/*.py video-recreator/scripts/*.py` passes
- [ ] `node --check` passes on modified `.js` files
- [ ] Relevant `env_check.py`, `scaffold.py`, `render.py --lint`, or `verify.py` checks were run
- [ ] No generated workspace outputs (`ev_source/`, `blueprint/`, `recreation/`, `out/`, or media binaries) are committed
- [ ] `README.md` / `SKILL.md` / `references/` updated if CLI flags, schemas, or workflows changed
