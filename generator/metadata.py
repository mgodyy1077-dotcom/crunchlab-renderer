#!/usr/bin/env python3
"""
Crunch Lab Sim - Deterministic Viral YouTube Shorts Metadata Generator (Zero Paid LLM)
Supports optional env overrides: OVERRIDE_TITLE, OVERRIDE_DESCRIPTION, OVERRIDE_TAGS.
"""

import json
import os
import random
import sys

TEMPLATES = {
    "press": {
        "titles": [
            "Hydraulic Press vs {accent} Crystal Tower #shorts",
            "Crushing {count} Glass Shards Under a Hydraulic Press #shorts",
            "Wait For the Final Crunch! {accent} Press ASMR #shorts",
            "Satisfying Hydraulic Press Crushing {accent} Glass #shorts",
            "Can This {accent} Glass Tower Survive the Press? #shorts",
        ],
        "desc_lines": [
            "Pure 3D physics satisfaction: a heavy brushed-steel hydraulic press slowly crushes a gleaming {accent} crystal and glass cube tower into {count} sparkling shards.",
            "Headphones recommended — 100% natural ASMR crunching and glass clinking sounds with zero background music.",
        ],
        "hashtags": ["#shorts", "#hydraulicpress", "#oddlysatisfying", "#asmr", "#3dsimulation"],
        "tags": [
            "hydraulic press", "hydraulic press crushing glass", "satisfying 3d simulation",
            "oddly satisfying", "asmr glass crunch", "no music asmr", "physics simulation",
            "blender 3d simulation", "crystal destruction", "satisfying shorts",
            "crushing glass cubes", "crunch lab sim", "relaxing asmr sounds", "3d physics"
        ],
    },
    "marbles": {
        "titles": [
            "{count} {accent} Marbles Pouring Through a Maze #shorts",
            "Oddly Satisfying {accent} Marble Run ASMR #shorts",
            "Listen to {count} Glass Marbles Clicking Together #shorts",
            "Hypnotic {accent} Chrome Pegboard Marble Cascade #shorts",
            "Pure ASMR: {count} Glossy Marbles vs Steel Maze #shorts",
        ],
        "desc_lines": [
            "Watch {count} glossy {accent} glass and chrome marbles cascade through a precision geometric steel pegboard maze.",
            "100% crisp natural ASMR marble clicking sounds — no music, just pure 3D physics relaxation.",
        ],
        "hashtags": ["#shorts", "#marblerun", "#oddlysatisfying", "#asmr", "#physics"],
        "tags": [
            "marble run", "satisfying marble run", "glass marbles asmr", "oddly satisfying",
            "3d physics simulation", "no music asmr", "blender simulation", "geometric maze",
            "satisfying shorts", "marble cascade", "crunch lab sim", "relaxing sounds",
            "chrome pegboard", "glossy marbles"
        ],
    },
    "shatter": {
        "titles": [
            "Dropping {accent} Crystal Cubes on Solid Steel #shorts",
            "The Sound When These {accent} Glass Cubes Shatter #shorts",
            "Satisfying {accent} Crystal Shatter Physics ASMR #shorts",
            "Watch {count} Glass Shards Explode in 3D #shorts",
            "Pure Glass Shatter ASMR — {accent} Edition #shorts",
        ],
        "desc_lines": [
            "Heavy jewel-toned {accent} crystal cubes drop one by one onto a brushed-metal impact plate and shatter into {count} glossy shards.",
            "Turn your volume up for crisp, natural glass-shattering ASMR with no background music.",
        ],
        "hashtags": ["#shorts", "#glassshatter", "#oddlysatisfying", "#asmr", "#3danimation"],
        "tags": [
            "glass shattering asmr", "crystal cubes shattering", "satisfying destruction",
            "oddly satisfying", "3d physics simulation", "no music asmr", "blender rigid body",
            "glass breaking sounds", "satisfying shorts", "crunch lab sim",
            "relaxing asmr", "3d simulation", "crystal smash"
        ],
    },
    "domino": {
        "titles": [
            "Hypnotic {accent} Spiral Domino Chain Reaction #shorts",
            "The Sound of {count} Glass Dominoes Falling #shorts",
            "Satisfying {accent} Metal Domino Spiral ASMR #shorts",
            "Wait Until the Chrome Ball Hits the Spiral! #shorts",
            "Perfect {accent} Domino Chain Reaction in 3D #shorts",
        ],
        "desc_lines": [
            "A heavy chrome steel sphere triggers a seamless spiral chain reaction of {count} glossy {accent} glass and metal dominoes.",
            "Listen to the rising ASMR clacking rhythm — 100% natural sound effects, zero music.",
        ],
        "hashtags": ["#shorts", "#domino", "#oddlysatisfying", "#asmr", "#chainreaction"],
        "tags": [
            "domino chain reaction", "spiral dominoes", "satisfying dominoes", "domino asmr",
            "oddly satisfying", "3d physics simulation", "no music asmr", "blender 3d",
            "satisfying shorts", "crunch lab sim", "relaxing clacking sounds",
            "chrome ball domino", "physics animation"
        ],
    },
}


def main():
    events_path, out_json, video_path = sys.argv[1], sys.argv[2], sys.argv[3]
    extra = json.loads(sys.argv[4]) if len(sys.argv) > 4 else {}

    with open(events_path, "r", encoding="utf-8") as fp:
        ev = json.load(fp)

    scenario = ev["scenario"]
    seed = int(ev["seed"])
    accent = ev.get("accent_name", "Crystal")
    count = int(ev.get("object_count", 64))

    rng = random.Random(seed * 31 + 7)
    tpl = TEMPLATES[scenario]

    override_title = os.environ.get("OVERRIDE_TITLE", "").strip()
    override_desc = os.environ.get("OVERRIDE_DESCRIPTION", "").strip()
    override_tags = os.environ.get("OVERRIDE_TAGS", "").strip()

    if override_title:
        title = override_title[:95]
    else:
        title = None
        candidates = list(tpl["titles"])
        rng.shuffle(candidates)
        for t in candidates:
            cand = t.format(accent=accent, count=count)
            if len(cand) < 70 and cand.endswith("#shorts"):
                title = cand
                break
        if not title:
            title = f"Satisfying {accent} 3D Physics ASMR #shorts"[:69]

    if override_desc:
        description = override_desc
    else:
        desc_body = " ".join(line.format(accent=accent, count=count) for line in tpl["desc_lines"])
        hashtags = " ".join(tpl["hashtags"])
        description = (
            f"{desc_body}\n\n"
            f"Subscribe to Crunch Lab Sim for daily 3D physics & ASMR simulations (no music).\n\n"
            f"{hashtags}"
        )

    if override_tags:
        tags = [t.strip() for t in override_tags.split(",") if t.strip()]
    else:
        tags = tpl["tags"]

    meta = {
        "channel": "Crunch Lab Sim",
        "title": title,
        "description": description,
        "hashtags": tpl["hashtags"],
        "tags": tags,
        "category_id": "28",
        "language": "en",
        "made_for_kids": False,
        "audio_license": "CC0 / 100% original procedural physical-modeling synthesis (no music)",
        "video_path": video_path,
        "seed": seed,
        "scenario": scenario,
        "palette": ev.get("palette"),
        "duration_s": ev.get("duration_s"),
        "fps": ev.get("fps"),
        "resolution": "1080x1920",
        "event_count": len(ev.get("events", [])),
        **extra,
    }

    with open(out_json, "w", encoding="utf-8") as fp:
        json.dump(meta, fp, indent=2)
    print(f"[metadata] Saved -> {out_json} | Title ({len(title)} chars): {title}")


if __name__ == "__main__":
    main()
