# Crunch Lab Renderer

Automated headless 3D physics & destruction YouTube Shorts renderer for **Crunch Lab Sim** (`@crunchlabsim`), powered by **Blender 5.3.1 (Cycles CPU + OpenImageDenoise)** and **GitHub Actions**.

## Features
- **4 Procedural 3D Scenarios:** Hydraulic Press (`press`), Marble Maze (`marbles`), Crystal Cubes Shatter (`crystal`), and Spiral Dominoes (`dominoes`) — plus `random`.
- **100% CC0 Procedural ASMR Audio:** Physics-collision-synced sound synthesis (no background music), normalized to `-14 LUFS`.
- **Vertical Shorts Output:** `1080x1920` H.264 MP4 + AAC 192k audio, published directly as a GitHub Release asset.
- **n8n Cloud Integration:** Optional `callback_url` POSTs metadata + release asset download URL to an n8n publish webhook.

## Trigger via GitHub Actions (`workflow_dispatch`)
```bash
gh workflow run render.yml \
  -f scenario=press \
  -f seed=2026 \
  -f duration_sec=15
```

### Inputs
| Input | Default | Description |
|---|---|---|
| `scenario` | `random` | `press`, `marbles`, `crystal`, `dominoes`, or `random` |
| `seed` | *(auto)* | Integer or string seed for deterministic simulation & color palette |
| `duration_sec` | `15` | Video length in seconds (30 fps) |
| `callback_url` | `""` | Optional n8n Webhook URL to POST result JSON |
| `title` | `""` | Optional YouTube title override |
| `description` | `""` | Optional YouTube description override |
| `tags` | `""` | Optional comma-separated YouTube tags override |
