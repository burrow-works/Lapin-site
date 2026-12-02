# lapin-cron: Lapin's clock

GitHub's own schedules stopped being reliable: in early December 2026 `terrain-status` ran 4 times in 4 days instead
of every 30 minutes, and `watch-openings` skipped days. This Cloudflare Worker starts both on time by asking GitHub
to run them (`workflow_dispatch`), on the same schedule their workflows ask for. It reads nothing, keeps nothing and
sends nothing but that request. The workflows keep their own `schedule:` too, as a backup.

## Set it up (about 10 minutes, once)

**1. A GitHub token that can only start lapin-site's workflows**

github.com → your picture → Settings → Developer settings → Personal access tokens → **Fine-grained tokens** →
Generate new token.

- Token name: `lapin-cron`
- Resource owner: **burrow-works** (if the organization has to approve fine-grained tokens, approve it under the
  organization's Settings → Personal access tokens)
- Expiration: the longest allowed (put a reminder in your calendar to renew it)
- Repository access: **Only select repositories** → `burrow-works/lapin-site`
- Permissions → Repository permissions → **Actions: Read and write** (nothing else)

Copy the token; GitHub shows it once.

**2. Deploy the Worker** (on your computer, where you already use wrangler for burrow-api)

```bash
cd lapin-site/cron
npx wrangler deploy
npx wrangler secret put GH_TOKEN
```

Paste the token when `secret put` asks for it.

**3. Check it**

Within half an hour, lapin-site's Actions tab shows a `terrain-status` run started by `workflow_dispatch`, and one
every 30 minutes after that (06:00 to 00:30 Eastern, November to April). `npx wrangler tail` shows a line only when
GitHub refuses a request (an expired token shows as HTTP 401).

## Files

- `wrangler.toml`: the two schedules, the repository, no public URL.
- `src/index.js`: one request per schedule.
- `test.mjs`: `node cron/test.mjs` checks the schedules match and the request is the one GitHub expects.
