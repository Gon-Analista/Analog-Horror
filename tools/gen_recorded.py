"""Builds the game's sounds into game/assets/audio out of real recordings
(all CC0) and a natural voice; the building's frights have their own script,
gen_frights.py. The recordings are not in the repository. To rebuild:

    npm pack game-sound-effects@0.2.2 sfx-brain-kit@1.0.1 \\
        com.mavrodiev.asset-library@1.4.0 supersonic-scsynth-samples@0.107.0 \\
        @minicut/music-samples-1@1.0.0 @minicut/music-samples-2@1.0.0 \\
        @3sln/donki-lle-voice-multi@0.1.1 @3sln/donki-lle-voice-multi-2@0.1.1 \\
        @3sln/donki-lle-voice-multi-3@0.1.1
    (unpack each .tgz into <dir>/<name>, without the @scope; the two of
     MiniCut are minicut-music-samples-1 and -2)
    pip install numpy scipy sherpa-onnx ; ffmpeg
    python tools/gen_recorded.py <dir> [sound...]

  rec_house      the buildings: air, lamps, doors, pipes, public address
  rec_player     steps, loose things, the camcorder, the television, the menu
  rec_visita     the Visita: voice, body, the chase, taking you
  rec_presenter  the Presentadora: her lines and what goes with her
  rec_music      the menu, the show's theme, her music box

A full build also writes the table of sources, RECORDED_CREDITS.md. The voice
is generated anew if <dir>/voice-cache is not kept, never twice the same.
"""
import sys
from concurrent.futures import ProcessPoolExecutor

import rec_audio
import rec_house  # noqa: F401 (each registers its sounds)
import rec_music  # noqa: F401
import rec_player  # noqa: F401
import rec_presenter  # noqa: F401
import rec_visita  # noqa: F401
from gen_audio import OUT

START, END = "<!-- sonidos -->", "<!-- /sonidos -->"


def credits(used: dict) -> None:
    """The table of what went into each sound."""
    path = OUT / "RECORDED_CREDITS.md"
    text = path.read_text(encoding="utf-8")
    rows = [f"| `{name}` | {', '.join(used[name])} |" for name in sorted(used)]
    table = "\n".join(["| Sonido | Grabaciones |", "|---|---|"] + rows)
    path.write_text(text[:text.index(START) + len(START)] + "\n" + table + "\n" + text[text.index(END):], encoding="utf-8")


def main() -> None:
    asked = sys.argv[2:]
    used = {}
    with ProcessPoolExecutor(4) as pool:
        for r in pool.map(rec_audio.build, asked or list(rec_audio.BUILDERS)):
            used[r["name"]] = r["used"]
            if abs(r["got"] - r["want"]) > 1.5:
                print(f"      {r['name']}: {r['got']} dB, not {r['want']}")
    if not asked:
        credits(used)


if __name__ == "__main__":
    main()
