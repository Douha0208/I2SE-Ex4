"""Did a change alter the steering? Replays recordings with the code + config.json of a git version and
with the current ones, and prints the first moment where the commands differ (first bend: keep it equal).

    .venv/bin/python tools/compare_commands.py HEAD output/race_20261226_182048 [more recordings]

Open loop: the pictures stay the same, so this shows the decisions, not where the car would have gone."""
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUN = """
import sys, json, cv2
sys.path.insert(0, sys.argv[1] + "/src")
from lane import Controller, LaneDetector
cap, det, ctrl, out = cv2.VideoCapture(sys.argv[2]), LaneDetector(), Controller(), []
while len(out) < 60 * 25:
    ok, f = cap.read()
    if not ok: break
    out.append(ctrl.update(det.detect(f), f.shape[1], f.shape[0]))
print(json.dumps(out))
"""


def commands(folder, video):
    import json
    r = subprocess.run([sys.executable, "-c", RUN, str(folder), str(video)], capture_output=True, text=True, check=True)
    return json.loads(r.stdout.splitlines()[-1])


if len(sys.argv) < 3:
    raise SystemExit(__doc__)
with tempfile.TemporaryDirectory() as old:
    tar = subprocess.run(["git", "archive", sys.argv[1], "src", "config.json"], cwd=ROOT, capture_output=True, check=True)
    subprocess.run(["tar", "-x", "-C", old], input=tar.stdout, check=True)
    for run in sys.argv[2:]:
        video = (Path(run) / "original.mp4").resolve()
        if not video.exists():
            raise SystemExit(f"No recording: {video}")
        a, b = commands(old, video), commands(ROOT, video)
        i = next((i for i, (p, q) in enumerate(zip(a, b)) if p != q), None)
        print(Path(run).name, "no difference" if i is None else f"first difference at {i / 25:.1f} s")
        if i is not None:
            print("   old wheel/speed:", *(f"{w}/{s}" for w, s in a[i:i + 100:8]))
            print("   new wheel/speed:", *(f"{w}/{s}" for w, s in b[i:i + 100:8]))
