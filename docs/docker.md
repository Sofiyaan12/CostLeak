# CostLeak Docker Edition

**1.1.0 preview.** Official downloads are pending validation and publication. For the currently available version see [native installation](installation.md). The steps below apply once the release is available.

## First setup

1. Install [Docker Desktop](https://docs.docker.com/desktop/) and start it. Wait for the engine to be running. Use Linux containers, Docker Engine 28 or later and the bundled Compose plugin. On Windows, complete the Docker Desktop WSL setup if prompted.
2. From the [official releases](https://github.com/Sofiyaan12/CostLeak/releases), download the CostLeak setup ZIP for your computer. Choose **macOS arm64** for Apple silicon, **macOS amd64** for Intel, or **Windows** or **Linux** with **amd64** for Intel and AMD processors. Choose **arm64** for ARM computers with a supported Linux container engine. Check your operating system's About screen if unsure.
3. Extract the ZIP. Double-click **CostLeak Setup** (.app on Mac, .exe on Windows). On Linux, allow execution in the file's Properties and choose Run. Some managed devices block unsigned downloads. Follow your organization's approval process. Never disable system security. Preview builds lack notarization and Windows publisher signatures.
4. In the local browser window choose **Install or update CostLeak**. Stay connected for the first download. Choose **Open CostLeak**, bookmark [the welcome page](http://127.0.0.1:8000/welcome) and try the synthetic demo. Keep the setup file for repairs.

Setup uses a local Docker engine and a release-specific image digest. It requires no Python, source checkout, build or CostLeak account. Native pip and Docker have separate workspaces. Existing native records remain in place.

## Every day

Open Docker Desktop → **Containers** → **costleak**. Use ▶ **Start** and open your bookmark. Finish imports and save your work before clicking ■ **Stop**. Closing the browser leaves the service running. Use the existing container, since Run under Images omits CostLeak's storage and port settings.

After installation the cached app can run offline. New versions and replacement downloads need a connection. Docker Desktop itself may require account or licensing checks. The app publishes only on IPv4 loopback port 8000. Its bridge permits outbound traffic. Use a trusted, single-user computer. Local users and administrators with Docker access can reach local services or storage. Use disk encryption. Do not share the port or attach other containers to this network.

## Protect your data

Saved Warehouse datasets, workflow records, audit files and keys live together in **costleak-data**. Browser downloads stay on your computer. Unsaved analysis sessions expire. Deleting the container leaves the volume intact. Run Setup again to reconnect it. **Never delete the volume, prune unused volumes, reset Docker Desktop or uninstall its data without a verified backup.**

- **Back up** by stopping CostLeak, opening Docker Desktop → Volumes → costleak-data → Export and choosing a local file. Use a new dated name on encrypted storage. Keep a second protected copy. Desktop may require sign-in. Avoid cloud destinations. See [Docker volume management](https://docs.docker.com/desktop/use-desktop/volumes/) and the [offline alternative](docker-development.md).
- **Check a backup** by importing it into a new empty test volume on a separate Docker installation. Confirm the workspace folder is present. For a full check use the fresh installation procedure below and reopen a known dataset and audit entry.
- **Restore** on a fresh machine or separate clean Docker installation. Run the matching Setup once to create the labeled volume. Stop CostLeak before using it. Import the trusted Desktop export into that newly initialized, unused costleak-data volume. Import replaces the destination. If it contains records, stop and use a separate installation. Start CostLeak and verify the Warehouse, dates, totals and audit history. Keep the original until verified.
- **Upgrade** by stopping CostLeak, backing up, then opening the newer official Setup and selecting Install or update. It reuses the same volume. Verify saved data before resuming work. For rollback restore the pre-upgrade backup on a clean installation of the matching older version.

## If something goes wrong

- **Port busy** — stop your other CostLeak instance. Ask the owner about any unfamiliar service. Setup never needs to terminate it.
- **Cannot connect** — check Docker Desktop is running in the same local context, then use Start and wait for a healthy status. Open the bookmark again. For a missing container reopen Setup.
- **Storage warning or missing data** — stop. Check the selected Docker context and volume name. Keep the volume and backup. Do not change permissions, initialize over existing records or post logs containing private data.
- **Download failed** — check disk space, internet access and availability of the matching official release.

## Cost

Check [Docker Desktop licensing](https://docs.docker.com/subscription-billing/desktop-license/) before installation. Free categories include personal use, education, non-commercial open source and small businesses with both fewer than 250 employees and under US$10 million annual revenue. Larger commercial organizations and government entities need a paid subscription. For a free alternative use [Docker Engine on Linux](https://docs.docker.com/engine/install/) with Compose, directly or inside a local Linux VM. Desktop's graphical controls require Desktop.
