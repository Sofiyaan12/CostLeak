# Installing CostLeak 1.0.1

For the upcoming graphical installation, see [Docker Edition](docker.md). The following instructions cover the published native release.

Use Python 3.12 or later in a separate environment. For Anaconda, activate
the environment first. For example, run `conda create -n costleak python=3.12`
and then `conda activate costleak`. Use the same Python for installation and launch.

```sh
python -m pip install --upgrade costleak==1.0.1
python -m pip check
python -m costleak.cli --version
python -m costleak.cli launch
```

The wheel includes the dashboard. No Node.js installation, cloud account or
administrator session is needed. The equivalent console command is
`costleak launch`. Open http://127.0.0.1:8000/welcome if the browser does
not open. Use `--no-browser` to launch without opening a tab. Stop with
Ctrl+C. Keep port 8000 for the demonstration review and recovery workflow.

## Upgrading from 1.0.0

Stop the app first. Back up your workspace with the app closed. Upgrade in
the same environment and launch as the same user. Keep the existing
workspace location. No source edits, database conversion or reimport are
required. The default workspace is `.costleak` in your home directory.
To choose an existing private directory use `launch --root "path to workspace"`.
Use a dedicated directory, never a shared folder or the home directory itself.

### Windows

The conditional pywin32 dependency is installed by pip. Use a local NTFS
directory under your own Windows profile. New workspace directories receive
a protected access control list for the current user, Local System and
built-in Administrators, identified by SID. Files inherit private access.
CostLeak checks existing access before protecting compatible private
directories. It refuses unexpected grants, unsupported access rules,
links, junctions and other reparse points. Redirected profiles may need
an explicit private local workspace.

If an old directory is rejected, keep the original intact. Check the
owner and the Security tab in Properties with your administrator before
reusing it. Avoid granting Everyone access. A cloud-synced folder or
network drive is unsuitable. Do not run the application elevated to
work around access errors.

### macOS and Linux

New workspace directories use mode 0700. The launcher checks ownership,
rejects group or other access and uses a restrictive umask. The workspace
and its warehouse, workflow and audit directories must be real directories.

## Development

The source dashboard build requires Node 24 and npm. Run
`python scripts/build_frontend.py` before building packages.
The separate shared-filesystem batch coordinator requires POSIX file
locking. Encrypted disk images use macOS tools. Neither is required for
the local dashboard.
