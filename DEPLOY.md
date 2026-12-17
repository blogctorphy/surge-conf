# Deploying to GitHub Pages (blogctorphy account)

Prerequisite: the repo is **Public** (free GitHub Pages requires Public; the configuration contains no node passwords).

## 1. Create the repository

GitHub → New repository → Owner: `blogctorphy` → Name: e.g. `surge-conf` → Public → create (do not initialize with a README).

## 2. Push this repo

```bash
cd /path/to/this/repo
git remote add origin https://github.com/blogctorphy/surge-conf.git
git push -u origin main
```

If authentication is required, use a Personal Access Token in place of your password (Fine-grained with `Contents: Read and write` for that repo) or configure an SSH key.

## 3. Configure Pages

1. Repo → Settings → Pages → Build and deployment → Source: **GitHub Actions**.
2. Settings → Secrets and variables → Actions → Variables → New repository variable:
   - `SITE_URL` = `https://blogctorphy.github.io/surge-conf` (**no** trailing slash)
3. Actions → `Build & Deploy` → Run workflow (or wait for the next push).

## 4. Verify

- Both jobs in Actions are green: `build` (build + validate) and `deploy`.
- Open `https://blogctorphy.github.io/surge-conf/surge.conf`; the first line should be:
  `#!MANAGED-CONFIG https://blogctorphy.github.io/surge-conf/surge.conf interval=21600 strict=true`
- Open `.../reject-domainset.list`; it should be a plain domain list (not 404 and not an HTML error page).
- Compare checksums: `shasum -a 256 surge.conf` against `dist/SHA256SUMS` (build.py also writes `manifest.txt`).

## 5. Import into Surge

Surge → Configuration → Import configuration → From URL → paste `.../surge.conf`.
After the first install it checks for updates about every 6 hours; update immediately from the configuration page.

## 6. Nodes (currently none)

The configuration has no subscription groups, so everything is direct. To use a proxy:

- Manual nodes: add a line to `[Proxy]` in `profile.template.conf` (`name = protocol, host, port, params`), then change `🇨🇳 回国线路` / `🌍 国际线路` to `select, <node>, DIRECT` (or add a smart group), then push main.
- Subscription: add a group such as `📥 sub = select, DIRECT, policy-path=<url>, hidden=true` and reference it from the target group with `include-other-group="📥 sub"`.

## 7. Updating rules

Edit `rules/remote/*` → push main → CI recompiles and republishes. Surge re-downloads rule sets after their update interval (default 24h);
for faster updates add `update-interval=3600` to the relevant RULE-SET lines or update the configuration manually.

## Notes

- Never change the published URL (username/repo/page path): existing installs will get 404 and keep the old configuration.
- The repo is public = the configuration is public. Keep passwords and subscription URLs out of `[Proxy]` and `policy-path`.
- Before committing, check that no secrets are included: `git grep -nIE "password|passwd|token|secret"`.
