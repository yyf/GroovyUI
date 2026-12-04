# Contributing to GroovyUI

Thanks for helping improve the patch-bay for AI audio. This project is **Apache 2.0** for in-repo code; model weights keep their own licenses.

## Before you open a PR

```bash
./scripts/install.sh   # one-time (Python 3.11/3.12 venv + Studio deps; DFN uses 3.11 sidecar)
```

Then run tests from the repo root:

```bash
uv run pytest tests/ -q
uv run groovy-verify
cd apps/studio && npm test && npm run lint
```

CI runs with `GROOVY_INFERENCE_STUB=1`. For audio-facing changes, smoke **Real** inference locally when you can. Optional: `./scripts/install.sh --inference` for the AI inference extras group.

## Cold-machine gate (Real, Apple Silicon)

PR CI never proves cold Real. On a Mac that matches the [README OS contract](README.md#os-compatibility) (Apple Silicon; **min Sequoia 15**, **primary Tahoe 26**):

```bash
# Requires: uv + ffmpeg on PATH; Inference left on Real (not Stub)
GROOVY_INFERENCE_STUB=0 uv run pytest tests/test_cold_machine_hero.py -q -m integration
```

Expect **0 failed and 0 skipped** (includes `test_dfn_whisper_cofile_cold_machine_gate` — DFN sidecar + Whisper on the same project).

Multi-model runtime isolation PRs also keep these CI-safe gates green:

```bash
uv run pytest tests/test_runtime_isolation_gates.py tests/test_runtime_isolation.py -q
```

Warm ACE across BatchPrompt (Rescore) is on by default for Real `ace-step-*` GenerateAudio. Disable with `GROOVY_WARM_ACE=0`. Stub CI leaves warm off (`GROOVY_INFERENCE_STUB=1`).

Then smoke one featured template in the studio: **Render** → play the **cached** preview (patch-bay audition, not live inference).

Optional for maintainer weekly notes: Settings → **Copy clean-machine report** (privacy-safe snapshot) and paste into your lab log.

Intel Macs are unsupported for **Real MLX**; Linux/Windows Real remains lab/ticket-driven.

## Dev session

```bash
./scripts/dev.sh
```

API on `:8188`, Vite studio on `:5173`.

## Crowdsourced catalog requests (no PR required)

Users can file GitHub issues from Studio (browser deep link — no token in the app):

| Template | Studio entry |
|----------|----------------|
| [Model request](.github/ISSUE_TEMPLATE/model_request.yml) | Model Browser → **File GitHub request** (blank form next to Commercial OK, or prefilled from Discover / unknown model) |
| [Blueprint request](.github/ISSUE_TEMPLATE/blueprint_request.yml) | Patch Generation → **Blueprint request** |
| [Node request](.github/ISSUE_TEMPLATE/node_request.yml) | Patch Generation (missing types) → **Node request** |

Maintainer playbooks: [MODEL_REQUEST_PLAYBOOK.md](.github/MODEL_REQUEST_PLAYBOOK.md), [BLUEPRINT_REQUEST_PLAYBOOK.md](.github/BLUEPRINT_REQUEST_PLAYBOOK.md).

Forks can set `VITE_GROOVY_GITHUB_REPO=owner/repo` when building studio so issue links target your fork.

## What not to commit

- `docs/internal/` (local planning only — gitignored)
- `.groovy/`, `.env`, `.secrets/`, `studio_settings.json`, tokens, or absolute paths with credentials
- Broad `git add .` without checking the above

See [SECURITY.md](SECURITY.md).

## Code style

- Match surrounding modules; smallest PR that solves one problem.
- New registry entries: follow `tests/test_seed_catalog_quality.py` and the model request playbook.
- **Patch-bay, not a DAW** — offline render + cached audition; avoid live-engine scope creep in studio PRs.

## Questions

Use GitHub Issues for bugs and feature discussion. Prefer the request templates when asking for new verified models, nodes, or templates.
