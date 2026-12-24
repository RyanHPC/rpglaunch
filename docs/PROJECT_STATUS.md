# Project status

The source reports **0.1.8**. Work since the release is listed under [Unreleased](../CHANGELOG.md). The Qt Widgets stockbook is the default desktop; Tk remains the fallback path. The CLI shares detection, library and launch code with the desktop.

The maintainer reports successful real-game launches across all seven supported engines. This is machine-specific startup evidence, not universal support. See [compatibility](COMPATIBILITY.md) for exceptions and reporting instructions.

Automated tests cover synthetic projects, runner selection, settings, Qt interactions, audio and script adapters. Some checks depend on local tools. `tools/bench_ui.py` benchmarks a synthetic library; `tools/smoke_games.py` is a separate maintainer utility with machine-specific paths and an opt-in real execution mode. Neither is a substitute for reviewing gameplay, sound and saves.

The [roadmap](ROADMAP.md) lists follow-up checks, not release commitments.
