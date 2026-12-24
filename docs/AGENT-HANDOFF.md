# Handoff 0.1
- Python local HTTP server, only loopback, profile-scoped SQLite; UI plain JS. Core decoupled from UI. No gameplay automation or credentials.
- Deliverable: reproducible synthetic recognition, catalog editing, manual training, unknown handling, review results, history/CSV and explicit ADB screenshot.
- Next: collect user-provided screenshot samples, calibrate portrait areas, measure precision/recall on a held-out set, include variants and visually similar heroes, improve confidence/margins before real usage.
- Keep source scores/modes separate from custom tier values; use source dates, never infer live availability or sale price.
- Do not call publisher systems or automate gameplay without explicit publisher authorization.
- Acceptance: demo 4 exact matches, unknown without templates, save/restart/read history, separate profiles, real capture tested only when a device and permitted environment are available.
