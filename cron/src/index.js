// Lapin's clock (Dec 2026). On each cron in wrangler.toml it asks GitHub to run one of lapin-site's workflows
// (workflow_dispatch). It sends nothing else anywhere and keeps no data. GH_TOKEN is a fine-grained token that can
// only run workflows on burrow-works/lapin-site (Actions: read and write); set it with `wrangler secret put GH_TOKEN`.

export const WORKFLOWS = {
  "7,37 0-5,11-23 * 1-4,11,12 *": "terrain-status.yml",
  "17 11 * * *": "watch-openings.yml",
};

export async function dispatch(env, workflow, fetchFn = fetch) {
  const url = `https://api.github.com/repos/${env.REPO}/actions/workflows/${workflow}/dispatches`;
  const res = await fetchFn(url, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${env.GH_TOKEN}`,
      Accept: "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
      "User-Agent": "lapin-cron",
    },
    body: JSON.stringify({ ref: "main" }),
  });
  // GitHub answers 204 No Content when the run is queued. Anything else shows in `wrangler tail` and the dashboard.
  if (res.status !== 204) {
    console.log(`${workflow}: HTTP ${res.status} ${await res.text()}`);
  }
  return res.status;
}

export default {
  async scheduled(event, env, ctx) {
    const workflow = WORKFLOWS[event.cron];
    if (!workflow) {
      console.log(`no workflow for cron ${event.cron}`);
      return;
    }
    ctx.waitUntil(dispatch(env, workflow));
  },
};
