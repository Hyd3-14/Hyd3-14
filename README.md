# Hyd3-14

Software engineering student interested in **security**, **developer experience**, and **practical web infrastructure**.

I enjoy building software that is easier to develop, review, deploy, and operate safely.

## Current Focus

- Secure web application development and authorization design
- CI/CD, GitHub Actions, repository automation, and developer tooling
- Cloudflare / Supabase-based web infrastructure
- Software supply-chain security and vulnerability analysis
- AI-assisted software development with explicit review and validation
- Agent Skills and harness engineering — making AI agents work reliably inside real repositories

## Selected Work

### [skills](https://github.com/Hyd3-14/skills)

Agent Skills I wrote from real work, published as open source.

- **github-issue-artifacts** — HTML artifacts on GitHub Issues that actually render in the sandboxed preview
- **temp-workspace-hygiene** — scratch-file discipline for agents: fixed homes, a manifest, and a two-stage trash lifecycle
- **prune-merged-branches** — safe cleanup of merged branches and worktrees, squash merges included

### [repo-template](https://github.com/Hyd3-14/repo-template)

A reusable GitHub repository baseline for personal and small-team projects.

It includes conventions and automation around CI, dependency updates, security checks, labels, Issue Forms, documentation, and AI-agent workflows.

## Open Source Contributions

I often report bugs with reproducible environments, logs, source-level investigation, and a concrete hypothesis when possible.

- **[Win-CodexBar #455](https://github.com/nesszer/Win-CodexBar/issues/455)** — Reported a Brave cookie-import failure and documentation mismatch around Chromium App-Bound Encryption. **Fixed and merged in [PR #460](https://github.com/nesszer/Win-CodexBar/pull/460)**.
- **[Orca #18825](https://github.com/stablyai/orca/issues/18825)** — Traced AI Action Recipe submission failures to a hard-coded Enter path that ignored the configured Codex submit key.
- **[Orca #18670](https://github.com/stablyai/orca/issues/18670)** — Identified `encoding: 'buffer'` passed to `spawnSync()` as the cause of a Windows cookie-import failure before DPAPI decryption. **Closed as completed**: the fix landed in [PR #28225](https://github.com/stablyai/orca/pull/28225), superseding my regression-tested [PR #19298](https://github.com/stablyai/orca/pull/19298).
- **[OpenFamily #152](https://github.com/NexaFlowFrance/OpenFamily/pull/152)** — Added the complete Japanese localization: UI strings plus a full translation of the installation guide (40 files, +2,315 lines). **Merged** on Nov 22, 2026.
- **[Orca #46265](https://github.com/stablyai/orca/issues/46265)** — Proposed a first-class entry point for Bots in Orca Mobile (Bots tab / Feed), with screenshots of the current navigation. **Closed as completed**: a dedicated Bots tab (`MobileHomeBotsTab`) was implemented in [PR #48822](https://github.com/stablyai/orca/pull/48822).
- **[Orca #46227](https://github.com/stablyai/orca/issues/46227)** — Reported that Antigravity bots fail to start because the bot runtime drops standing instructions. **Closed as completed**: fixed in [PR #48305](https://github.com/stablyai/orca/pull/48305) by routing Antigravity chats and bots through `agy acp`.
- **[Orca #46219](https://github.com/stablyai/orca/issues/46219)** — Reported that a stale empty daemon pid file permanently blocks the terminal daemon (EEXIST in `publishEndpointOwnership`) and silently stops orcad updates. **Closed as completed**: the fix had landed in [PR #39825](https://github.com/stablyai/orca/pull/39825), and the one-time cleanup for already-wedged hosts was confirmed on the issue.

## Writing

- [Qiita](https://qiita.com/Hyd3-14)
- [Zenn](https://zenn.dev/hid3_14)

## Contact

- Email: [hyd3.dev@gmail.com](mailto:hyd3.dev@gmail.com)
- X: [@Cobalt_14](https://x.com/Cobalt_14)

## Support

If my skills, templates, or bug reports saved you time, you can support my open-source work:

[![Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/hyd3_14)

## GitHub Stats

![GitHub profile details](https://github-profile-summary-cards.vercel.app/api/cards/profile-details?username=Hyd3-14&theme=gruvbox)

![GitHub stats](https://github-profile-summary-cards.vercel.app/api/cards/stats?username=Hyd3-14&theme=gruvbox)
![Repositories per language](https://github-profile-summary-cards.vercel.app/api/cards/repos-per-language?username=Hyd3-14&theme=gruvbox)
