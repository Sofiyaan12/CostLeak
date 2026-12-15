> For the current Suite installer, tenant paths and additional functionality, use SUITE.md first. The launcher paths below apply to the earlier Operations build.

# CostLeak operations preview

For local testing with synthetic data. Base 839c17038f91d4a77ed2200f9c57a4f8250cc0c8. Apache 2.0. No version bump. Do not upload the test packages.

## Run on macOS

Save CostLeak-Operations.pyz in Downloads. Run the following from Terminal. Python 3.12, Git, internet access for packages and an existing local clone at ~/Projects/CostLeak are required.

```sh
~/Projects/CostLeak/.venv/bin/python ~/Downloads/CostLeak-Operations.pyz
```

The installer makes a separate local clone at ~/Projects/CostLeak-Operations and removes its origin. It stages the source patch only. Its rebuilt web assets are working tree changes. Avoid git add -A. The patch and test evidence are in qa-output. Use --prepare-only to skip installing and starting. Use --dest with a new path for a second installation. The local environment uses requirements.txt plus optional ML, PostgreSQL and encryption packages. Rerun the same command to restart. Sign in as admin on http://127.0.0.1:8181 and open Help. Stop with Ctrl+C. Back up your private-workspace directory before removing qa-output.

## Local access

```sh
cd ~/Projects/CostLeak-Operations
source .venv/bin/activate
ROOT="$PWD/qa-output/private-workspace"
python -m costleak.enterprise.workspace "$ROOT" --user reviewer --role reader
python -m costleak.enterprise.workspace "$ROOT" --user reviewer --role disabled
python -m costleak.enterprise.workspace "$ROOT" --port 8181
```

The second account command disables the reviewer. Setting a password or disabling an account revokes its sessions. Reader allows GET/HEAD including exports. Admin permits changes. Local operators manage accounts from the terminal. Sessions last one hour. Ten failed attempts in a minute temporarily throttle the whole workspace. The events table in accounts.db records login attempts, account changes and authenticated API requests. It is mutable, not a compliance ledger.

Only this launcher enforces the new sign-in. The existing costleak launch and development servers retain their prior configuration. Never run them against this private directory. One team per private directory, process and port. All signed-in users share that team's records. Cookies are host scoped and unrelated local services can share the same host. Use a dedicated OS account and browser profile per trust boundary. Close other tabs and clear browser data when switching accounts. No cross-tenant service, SSO, TLS, encryption of live data or independent penetration assessment. Keep it on loopback.

## Encrypted offline recovery

Stop the service and all writers first. Use a new, protected key outside the workspace. Store it separately. Use a trusted, encrypted filesystem for the restore scratch directory. The restore target must not exist.

```sh
python -c 'import secrets,os; os.umask(0o077); open("qa-output/backup.key","xb").write(secrets.token_bytes(32))'
python -m costleak.enterprise.vault backup "$ROOT" qa-output/team.enc qa-output/backup.key
python -m costleak.enterprise.vault restore qa-output/team.enc qa-output/recovered qa-output/backup.key
```

AES-256-GCM authenticates before extraction. Restores check account DB integrity and snapshot hashes and revoke sessions. No online consistency, automated rotation, replication, or recovery time guarantee. Restore includes old passwords and roles. Review accounts before starting a recovered directory.

## Data and schedules

Create a trusted local JSON job. Supply an absolute CSV path. For SAP-style exports use XBLNR, LIFNR, WRBTR, WAERS and AUGDT. For Oracle-style exports use INVOICE_NUM, VENDOR_ID, INVOICE_AMOUNT, INVOICE_CURRENCY_CODE and CHECK_DATE. Verify signs, units and dates before importing. These are sample mappings, not live ERP connectors. Use signed decimal amounts, ISO dates and three-letter currency codes. The job rejects incomplete monetary rows or invalid mapped values. The interactive wizard remains available for partial review.

```json
{"kind":"csv","file":"/absolute/export.csv","profile":"sap","name":"Invoices","net_limits":{"USD":"10000.00"}}
```

```sh
export COSTLEAK_WAREHOUSE="$ROOT/warehouse"
python -m costleak.enterprise.jobs job.json
python -m costleak.enterprise.jobs job.json --interval 3600
```

The second invocation repeats after each successful run plus the interval. Stop with Ctrl+C. No daemon, email or retry. Results go to stdout and job-history.db. Alerts compare all-status net totals strictly above per-currency thresholds. Job snapshots use a 4096-row conversion batch. Temporary disk and final storage are needed. Avoid concurrent writers. For SQLite use kind sqlite, file and view. For PostgreSQL supply COSTLEAK_PG_DSN through your environment using a read-only account, configure TLS for remote databases, omit file and use a job like this.

```json
{"kind":"postgres","view":"public.invoices","name":"Invoices","mapping":{"total_amount":"net","currency":"cur"},"net_limits":{"EUR":"5000"}}
```

## Scale and assurance

```sh
python -m benchmarks.global_screen --rows 1000000 --mb 512
python -m costleak.enterprise.partitioned map a.parquet part-a.parquet
python -m costleak.enterprise.partitioned map b.parquet part-b.parquet
python -m costleak.enterprise.partitioned reduce part-a.parquet part-b.parquet
```

Map each disjoint canonical file once. Maps can run independently on separate machines. Bring all outputs to one reducer exactly once. Input requires decimal scale 2 and string currency. Positive supplier ID, invoice ID, currency and amount matches count extra references across files. This includes all statuses and cannot prove duplicate payment. Missing monetary fields are grouped separately. The reducer trusts worker outputs. No scheduler for distributed execution, partition ledger, failure recovery or all-detector parallelization. DuckDB memory settings exclude other process memory. Allow disk for spilling. Do not attempt 10 billion rows on an 8 GB laptop.

## Coverage and open work

- v0.10 Mixed warehouse reviews retain undated totals and dated trends. Full detection still requires valid 15-field transactions within the interactive cap. Raw upload date handling is unchanged.
- v0.11 Optional local account mode and offline backups only. See limitations above. Persistent investigation workflows are still demo-only.
- v0.12 Streaming merge, independent maps and single reducer. No ten-billion-row validation.
- v0.13 Isolation Forest uses floats for scoring and exact source strings for display. Median distance adds context, not attribution. First 10,000 eligible rows can bias results. The rolling median remains the baseline. A 24-month streak adds seasonal naive comparison over the same last 12 targets. No calibrated accuracy or real enterprise labels.
- v0.14 Local scheduled imports, read-only SQL and example ERP mappings. No direct SAP/Oracle API, incremental sync or outbound alert delivery.
- v0.15 and release QA retain snapshot checks and build freshness gates. Help is new. Full redesign, accessibility audit, disaster drills, load testing and production review remain open.

## Reproduce

Use Python 3.12 and Node 24. From a fresh patched tree run python scripts/build_frontend.py before building packages. Avoid reusing stale setuptools build directories. For additional QA install build, playwright and optionally pgserver, then run python -m playwright install chromium, python -m pytest -q, python -m qa.workspace_browser, npm --prefix frontend run lint and (cd frontend && node --test tests/*.mjs). pgserver is only for the disposable SQL integration test. Missing optional dependencies can skip tests. Follow RELEASE_VALIDATION.md for wheel parity. Keep live workspaces outside source archives.
