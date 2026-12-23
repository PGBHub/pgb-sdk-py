# Publishing

Package: **pgbhub** (PyPI). Run these after this change is merged to `main`; publishing is the owner's step.

## Once

Create a PyPI account with two-factor authentication and an API token. Check the name is still free:
`https://pypi.org/project/pgbhub/` should answer 404.

## Publish

```bash
git checkout main && git pull
python3 -m venv /tmp/pub && . /tmp/pub/bin/activate
pip install --upgrade build twine pytest
pip install . && python -m pytest -q tests
rm -rf dist build *.egg-info
python -m build
twine check dist/*
twine upload dist/*          # user: __token__   password: the API token
```

Instead of a token you can use the release workflow: on PyPI add a "trusted publisher" for `PGBHub/pgb-sdk-py`,
workflow `release.yml`, environment `pypi`, then `git tag v0.4.0 && git push origin v0.4.0`.

## Afterwards

The Console names this package only once it is listed as published: in `pgb-cloud`, add `"python"` to `PUBLISHED` in
`app/core/published_packages.py` (or set `PGB_PUBLISHED_PACKAGES` to include `python` on the fleet).
