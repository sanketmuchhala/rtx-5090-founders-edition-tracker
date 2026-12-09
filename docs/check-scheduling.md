# Check scheduling and monitor

## Roles

- **Railway** is the primary checker. FastAPI starts one daemon scheduler that checks immediately and then targets every five minutes.
- **GitHub Actions** runs at minutes 7, 22, 37, and 52 UTC. It asks the same Railway `/api/check` endpoint for the result.
- **The website** reads the coordinated endpoint for status. Its manual Check now request sets `force=true`.

## Avoiding duplicate retailer requests

The Railway process uses one lock and caches the most recent completed check
for 285 seconds. If GitHub or the website requests a result during that window,
the endpoint returns the saved result with `cached: true`. If the result is
older, the endpoint performs a fresh check under the same lock. The five-minute
interval and 285-second reuse window leave a short scheduling margin.

GitHub forces a fresh check before logging an in-stock alert if the reused
positive observation is older than the validator's two-minute freshness limit.
That way a recent negative result can be reused efficiently while an alert
still depends on a fresh, twice-confirmed retailer offer.

If the Railway API cannot be reached, the workflow runs `api.stock.check_all()`
on its runner and writes the repository snapshot. The workflow summary reports
whether it reused Railway, caused a check through Railway, or used the local
fallback. Railway's independent scheduler handles a missed/delayed GitHub
run; GitHub's schedule is not treated as a precise timer.

## Monitor page

Open [`monitor.html`](../monitor.html) to see:

- Railway check counts by caller and recent runtime events. These counts reset when the process restarts or deploys.
- The latest check time and result for each retailer.
- Recent GitHub workflow runs, their status, elapsed time, and links to the detailed job summaries.

The monitor reads Railway `/api/ops/status` and GitHub's public Actions API.
When Railway is offline, its runtime counters are unavailable; the GitHub job
history and the job summary remain available.
