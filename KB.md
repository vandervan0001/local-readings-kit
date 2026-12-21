# Maintenance notes

## Historical data

Check every device before generating demo history. A test with a modified demo configuration showed that the seeding loop could assign earlier timestamps to probe readings. A failed probe must leave its last valid timestamp unchanged.

Check the configuration on each database connection. A collector opens a fresh connection for each cycle, so checking only at startup missed a replacement database at the same path.

## Dashboard

Invalidate the chart and download together when the selection changes. A slow response once left the previous device’s CSV available under a new label. A server restart can also reuse the same device IDs for a different installation.

Keep “offline”, “missing” and “stale” separate. If the server is unreachable, the browser cannot confirm freshness. Resizing the page must preserve that state.

## Browser tests

Run these optional checks from the repository root with Node.js, npm and Python 3.11 or later.

```sh
npm ci --prefix tests --ignore-scripts
tests/node_modules/.bin/playwright-core install --only-shell chromium
node tests/browser.cjs
```

The test runs the real dashboard on a temporary loopback port and uses simulated data. GitHub Actions also installs Chromium’s Linux system dependencies.
