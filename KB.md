# Maintenance notes

## Historical data

Check every device before generating demo history. A test with a modified demo configuration showed that the seeding loop could assign earlier timestamps to probe readings. A failed probe must leave its last valid timestamp unchanged.

Check the configuration on each database connection. A collector opens a fresh connection for each cycle, so checking only at startup missed a replacement database at the same path.

## Dashboard

Invalidate the chart and download together when the selection changes. A slow response once left the previous device’s CSV available under a new label. A server restart can also reuse the same device IDs for a different installation.

Keep “offline”, “missing” and “stale” separate. If the server is unreachable, the browser cannot confirm freshness. Resizing the page must preserve that state.

Finish reading SQLite before sending CSV headers. An interrupted query once returned a partial download with HTTP 200. Send the byte count so clients can also detect interrupted transfers.

## Browser tests

Run these optional checks from the repository root with Node.js, npm and Python 3.11 or later.

```sh
npm ci --prefix tests --ignore-scripts
tests/node_modules/.bin/playwright-core install --only-shell chromium
node tests/browser.cjs
```

The test runs the real dashboard on a temporary loopback port and uses simulated data. GitHub Actions also installs Chromium’s Linux system dependencies.

Check the runner image against the pinned Playwright version before changing either. When the default image moved to Ubuntu 26.04, Playwright 1.60 stopped before launching Chromium.

## Guided setup

Bind a preview to the current configuration and consume it once. A failed second test used to leave the first confirmation valid. Save settings and the first reading together so a failed insert cannot strand a device.

Clear credentials and consent when the destination changes. Navigating back from a measurement once kept both fields for a different address. Keep passwords out of settings, URLs, backups and responses.

## Server installer

Caddy 2.6 on Ubuntu 24.04 rejected `caddy adapt --config -` because it read the hyphen as a filename. Use `/dev/stdin` with the Caddyfile adapter to validate the generated configuration on the installed version.
