# v0.15 development validation checkpoint
Install over commit 89180f6. Run build, lint and full pytest before committing. In Warehouse, validate each original and merged snapshot; check hash, row count and per-currency sample results. Hash is an integrity check, not proof of authenticity. Screening uses first eligible 10,000 rows, not representative sampling, and never estimates recoverable loss. Existing snapshot data is unchanged. Test auth separately with configured tokens and never expose the local server publicly. Live encryption, browser login, distributed detection, forecasting, ERP integrations, real-world accuracy and production readiness remain open. No release version bump is made.

## Dashboard packaging gate for source and wheel builds

Use a trusted clean release checkout and Node 24 (CI selects a pinned patch
version). The pre-existing checked-in web tree is not treated as release
evidence. Prepare the dashboard directly from the locked frontend:

```sh
python -m pip install build
python scripts/build_frontend.py
python -m build --sdist --wheel --outdir qa-output/direct
python -m pip wheel --no-deps qa-output/direct/*.tar.gz -w qa-output/from-sdist
python qa/verify_release.py --wheel qa-output/direct/*.whl \
  --wheel qa-output/from-sdist/*.whl --sdist qa-output/direct/*.tar.gz --negative
```

The staging command runs `npm ci` and the production build, replaces the
entire packaged web tree, and writes a manifest of the exact frontend inputs
and web files. Both PEP 517 artifact hooks reject missing, modified or stale
packages. The backend also checks the produced archives, so a stale file
in setuptools' build cache does not get a passing artifact. CI independently
checks wheel/sdist parity again; keep this step mandatory for release.
Do not hand-edit or commit the generated manifest. A clean source
checkout intentionally fails to build a package until staging has succeeded.
The published sdist would include the validated build and its inputs: an
end-user wheel build from that sdist needs Python build dependencies, but
does not rebuild the frontend or require Node/npm. The manifest checks build
consistency, not cryptographic provenance; trust comes from a fresh build
in the reviewed CI path. Dependency versions and CI components still need
their own review.

The `Local release artifact quality gate` workflow runs regression, builds and
checks both artifact paths, and launches the actual CLI from two clean
virtual environments outside the source tree. The browser compares every
route and checks validation, exploratory intelligence, exact displayed
cent totals, demo investigation and simulated recovery, audit, and JSON/PDF
downloads. Set this workflow as a required check in repository branch
protection before relying on it to gate release approval. It does not
publish, tag, deploy, or change the package version.
