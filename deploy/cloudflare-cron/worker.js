// Starts the shop's scheduled jobs: the host has no background worker, so a timer calls the API.
// The token is a secret of this Worker and the same value as CRON_TOKEN on the API.
const JOBS = {
  "*/5 * * * *": ["dispatch-paid-orders", "release-abandoned"],
  "*/30 * * * *": ["sync-tracking"],
  "0 * * * *": ["revalidate-publications", "index-photos"],
  "0 6 * * *": ["sync-catalogs", "refresh-rates", "purge-tokens", "review-sellers", "back-up-database"],
  // After the nightly checks: the administrators' list of what waits for them.
  "0 11 * * *": ["remind-admins"],
};

async function run(env, job) {
  // The free plan sleeps after 15 minutes without traffic: the first call wakes it up.
  const response = await fetch(`${env.API_URL}/internal/jobs/${job}`, {
    method: "POST",
    headers: { "X-Cron-Token": env.CRON_TOKEN },
    signal: AbortSignal.timeout(120_000),
  });
  console.log(job, response.status);
  if (!response.ok) throw new Error(`${job}: HTTP ${response.status}`);
}

export default {
  async scheduled(event, env, ctx) {
    for (const job of JOBS[event.cron] ?? []) ctx.waitUntil(run(env, job));
  },
};
