# Course videos for the real-video benchmark

`src/evaluate_lane.py` compares our line detection with 108 pictures labelled by hand (`tests/lane_labels.json`): 84 with a track and 24 without.
The pictures come from eight course videos. They belong to the course, so we do not copy them into this repository; the commands below get them
from the official places.

| Videos | Official source |
|---|---|
| `4.mp4`, `5.mp4`, `6.mp4`, `7.mp4`, `8.mp4` | Google Drive folder [Ex4_FPV](https://drive.google.com/drive/folders/1zMIV-rVv_wuREcIlwvaJFOS4YzLVBvpX), linked in the assignment (Q&A, "additional FPV videos") |
| `2026110811251900.mp4`, `2026110811270800.mp4` | Google Drive folder [Car go brrrr](https://drive.google.com/drive/folders/1jj92klRiupMEFItmWtfEUqrbJhAcGD6k), linked in the assignment (guideline 2a) |
| `20260629103348.mp4` | course starter code [naomital/my-car-control](https://github.com/naomital/my-car-control/tree/master/video), folder `video` |

## 1. Download (about 192 MB)
Linux, WSL or macOS, from the main folder of this repository. On Windows, download the eight files from the links above in a browser and put them into `videos\`.
```bash
cd videos
get() { curl -fL --retry 3 -o "$1" "https://drive.usercontent.google.com/download?id=$2&export=download&confirm=t"; }
get 4.mp4 12rRnMH9zll5lpz9j9q_2IIO0hhHIKDMc
get 5.mp4 10wYDUieM4m2DiCMgAWkUaa22FyMeaLZR
get 6.mp4 1D8xdYDRmH2aPCaqcGdU08ULCCknPXmz5
get 7.mp4 1nLGUVN9DxxVrC6ZrM-OFJNbcCj3yrsXI
get 8.mp4 1n2e-91zHp9VUKD_wERxt0h2qjFPR6ULH
get 2026110811251900.mp4 1OyW_ASvZeVzVn-mfx-c9-DGaPGE3Hght
get 2026110811270800.mp4 1d6jHi2niA6zLdFyZc0iFr5Er6ZQRyM6x
curl -fL --retry 3 -O https://raw.githubusercontent.com/naomital/my-car-control/e1d820c9c3bde271e873dcaa29175fae02693cf1/video/20260629103348.mp4
cd ..
```

## 2. Check that they are the same files
```bash
(cd videos && sha256sum -c SHA256SUMS)
```
All eight lines must end with `OK` (macOS: `shasum -a 256 -c SHA256SUMS`).

## 3. Run the benchmark (about one minute each)
```bash
.venv/bin/python src/evaluate_lane.py --videos videos --split validation
.venv/bin/python src/evaluate_lane.py --videos videos --split tuning
```
The settings come from `config.json`. Expected totals, repeated on 28 December 2026 with freshly downloaded files:

| Pictures | Validation (not used for tuning) | Tuning |
|---|---|---|
| White board | **34 of 36 (94%)** | 24 of 24 |
| Dark mat | **9 of 12 (75%)** | 10 of 12 |
| No track in the picture | **20 of 24 (83%)** | 18 of 24 |

"No track" counts 12 pictures twice, once with the white-board setting and once with the dark-mat setting. Correct means that no line is reported there.
