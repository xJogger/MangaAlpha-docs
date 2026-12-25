---
title: Feedback Center
description: Sign in with GitHub to generate a dedicated MangaAlpha feedback code, submit sanitized diagnostic logs and screenshots directly from the Admin Console, and track issue progress and community badges.
aside: false
---

# Official Feedback Center

Sign in with your GitHub account to issue a dedicated feedback code, then bind it in the MangaAlpha Admin Console (`Cache & Settings → Sanitized Diagnostics`) to submit bug reports, screenshots, and sanitized diagnostic logs in one click—no manual export or packaging required.

<FeedbackCenter />

---

### Privacy & Usage Notes

- **Why is GitHub OAuth required?**: Used strictly for identity verification and anti-abuse quotas. MangaAlpha requests only public profile metadata (`read:user`) and **never requests repository read or write permissions**.
- **Strict Permission Isolation**: A feedback code bound inside MangaAlpha can only submit new reports and sync redacted status summaries for your 5 most recent items. Full descriptions, private screenshots, and diagnostic bundles are only visible to you while signed in here and to maintainers—never publicly exposed.
- **Attachment Retention**: Screenshots and diagnostic log bundles in private cloud storage are automatically purged after 180 days. Text submission records, adoption counts, and community badges are preserved permanently.
- **Maintainer-Issued Core User Codes & Claiming**: GitHub-free feedback codes issued by maintainers work immediately inside the MangaAlpha Admin Console. If you later wish to browse your full history on this website, sign in with GitHub and claim the code on this page—the code hash stays unchanged and running instances do not need to re-bind.
- **Optional Automatic Sanitized Telemetry (Core Users)**: Authorized codes support silent daily uploads of strictly sanitized aggregate metrics (size buckets, hot-path timings, and startup/upgrade waterfalls—never book titles, paths, IPs, or credentials). You can inspect the exact payload or turn it off anytime in the Admin Console without affecting your display name, badges, or manual submissions. Automatic telemetry bundles are purged after 14 days.
- **Feature Requests & Security Advisories**: For public feature discussions, open a topic on [GitHub Issues](https://github.com/xJogger/MangaAlpha/issues/new?template=feature_request.yml). If you discover a potential security vulnerability, please follow our [Security & Privacy Boundaries](/en/reference/security) and report it privately via [GitHub Security Advisories](https://github.com/xJogger/MangaAlpha/security/advisories/new).
