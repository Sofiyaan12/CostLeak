# CostLeak Suite · development build

This guide supersedes the earlier Operations launcher instructions. The suite includes the original Operations patch plus further changes against 839c170. The previous preview stays separate. No existing accounts or data are migrated. Use synthetic data. No remote publication, GitHub workflow run or external financial access is included.

## Mac quick start

Save the installer in Downloads and run the command below. It needs Git, Python 3.12, a local CostLeak checkout with the base commit, and internet for packages.

```sh
~/Projects/CostLeak/.venv/bin/python ~/Downloads/CostLeak-Suite.pyz
```

Choose an admin password of 14–256 characters. Open http://studio.localhost:8282 in Chrome, sign in as admin and choose Datasets → Run demo analysis. Review System → Workspace activity for account events and job alerts. Help explains how to load your own files. Stop with Ctrl+C. Relaunch with the same command. Use --verify-only for setup without starting a server or --prepare-only to inspect source. First installation can use more than 1 GB. Files are under ~/Projects/CostLeak-Suite on the suite-preview branch. Generated web assets are deliberately unstaged. Use the source patch in qa-output/operations.patch for review. Never include workspace files in a commit.

## Workspace separation and encryption

The default directory is ~/.costleak-tenants/studio. Default files are not encrypted by the application. Each tenant uses a separate process, host-only cookies, data directory and port. Use a unique lowercase tenant name and a different port for each concurrent team. Launch a second test team with --tenant finance --port 8283. Requests to the wrong host or origin are rejected. No public binding. A shared OS user can read both directories. Separate OS accounts or containers and independent keys are necessary where operators do not trust one another. Never expose preview servers publicly. This is not a hosted tenant service.

Experimental Mac option for a NEW tenant only. Back up first and test on disposable data.

```sh
~/Projects/CostLeak/.venv/bin/python ~/Downloads/CostLeak-Suite.pyz --tenant protected --port 8284 --encrypted
```

This attempts to create and mount an AES-256 APFS sparse bundle via hdiutil with a nominal maximum size of 16 GB. Use a unique disk password. The launcher detaches after service exit. Verify the volume has detached before leaving the computer. macOS steps are untested here. Do not rely on them until you test mount, write, restart, restore and detach. Browser storage, downloads and external job inputs are outside the mounted volume. Do not point an external job at the unmounted tenant path. The following examples target the unencrypted studio test workspace.

```sh
cd ~/Projects/CostLeak-Suite
source .venv/bin/activate
ROOT="$HOME/.costleak-tenants/studio"
python -m costleak.enterprise.workspace "$ROOT" --user reviewer --role reader
export COSTLEAK_WAREHOUSE="$ROOT/warehouse"
```

For recovery, stop all writers, including jobs. Keep keys outside the workspace. Run the key creation once. Store a separate secure copy. Each drill creates another encrypted archive and verifies a temporary restore including snapshot hashes, accounts and database integrity. Provide encrypted temporary storage. Manage retention yourself.

```sh
python -c 'import secrets,os; os.umask(0o077); open("qa-output/drill.key","xb").write(secrets.token_bytes(32))'
python -m costleak.enterprise.drill "$ROOT" qa-output/archives qa-output/drill.key
```

## Imports

Use the job examples in OPERATIONS.md with the ROOT setting above. New read-only adapter kinds are sap and oracle. Credentials come from COSTLEAK_SAP_TOKEN or COSTLEAK_ORACLE_TOKEN. Set the corresponding COSTLEAK_SAP_URL or COSTLEAK_ORACLE_URL to the exact trusted HTTPS collection with deterministic ordering, appropriate currency and date semantics and small pages. Never add credentials to a URL or job file. Only use an approved read-only account. Supply an explicit mapping of canonical fields to actual scalar properties. This example assumes a custom view.

```json
{"kind":"sap","name":"Sandbox invoices","mapping":{"currency":"Currency","total_amount":"Amount","invoice_id":"Invoice"},"max_pages":100,"net_limits":{"EUR":"5000.00"}}
```

Use python -m costleak.enterprise.jobs job.json for a single pull. SAP OData d.results and value collections and Oracle items/hasMore offset pages are supported. Same-origin continuations only. The client rejects incomplete pagination and oversized pages. Test in a vendor sandbox before use. No token refresh, vendor-specific date conversion, change capture, signed amount inference, guaranteed source consistency or automated vendor reconciliation. Scheduled jobs stop on failure. Alerts are local. Adapter tests use mocks, not vendor services.

## Partitioned runs

Use new run directories on a trusted shared POSIX filesystem with reliable flock, hard links and atomic rename. All workers must see the same absolute paths and immutable inputs. Use canonical Parquet fields as described in OPERATIONS.md. Plan only disjoint extracts. A digest can identify byte copies, but will not catch every overlapping export.

```sh
python -m costleak.enterprise.cluster plan qa-output/run1 /absolute/a.parquet /absolute/b.parquet
python -m costleak.enterprise.cluster local qa-output/run1 --slots 2 --mb 256
```

For separate workers use worker instead of local, with --slots 2 --slot 0 on one host and --slots 2 --slot 1 on the other. Run finish qa-output/run1 on a coordinator after all workers return successfully. Rerun failed slots to resume. The coordinator validates output hashes and total row count. Only trust summary.json after a successful finish. One reducer still handles all global keys. There is no automatic fleet provisioning, built-in network transport or multi-host performance measurement.

## Validation and open release gates

Use python -m costleak.enterprise.evaluate labels.csv on independently adjudicated amounts. CSV headings are transaction_id,amount,currency,unusual with a binary 0/1 label, unique IDs and 30–10000 observations per currency. The amount-only Isolation Forest fits on the evaluation batch without labels. The comparison measures flags against labels on that batch. It does not estimate future accuracy or fraud losses. Independent labels are still required.

The evidence folder under qa-output contains the QA summaries, browser parity, responsive screenshots and synthetic benchmark data. The large run used python -m benchmarks.logical_scale --rows 10000000000 --workers 4 on Linux. It grouped generated integers with just 100000 distinct references. The independent per-key check compared exact sums and counts. No ten-billion-row file was loaded. The actual two-file Parquet screening results from the earlier Operations run are provided separately. Neither benchmark establishes full engine throughput.

Additional reproducible checks use python -m qa.tenant_browser and python -m qa.layout_matrix after installing Playwright Chromium and running python scripts/build_frontend.py with Node 24. Use a fresh checkout to avoid stale build caches. The updated workflow has not run remotely. The width and theme checks are smoke tests, not WCAG certification. Release gates remain independent security and accessibility reviews, macOS encrypted-volume testing, vendor sandbox tests, business-labeled evaluation, concurrency/load testing, production deployment review and realistic multi-node detection validation. Do not publish these artifacts as v1.0.
