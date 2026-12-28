# Results of the real car

All runs were driven by the program; nobody steered. Lap times come from the car's camera and the CSV clock, not from a stopwatch.
There was **no official competition result** to report: we have no recording or document of a judged race.

**The pink course track:** the pink track we drove at home (section 2) has exactly the same layout as the pink track used in the classroom. "At home" and
"at the university" say only where a run was recorded.

## 1. At the university, 27 December 2026, evening (Building 58)

One-minute runs with the **general controller**, `./go.sh general 30`, settings `config_general.json`:

| Run | Board | Full laps in 60 s | Lap times (about +-0.5 s) |
|---|---|---|---|
| [175128](races/race_20261227_175128) | pink course track (floor mat) | 3 | 18.3, 18.6, 19.0 s |
| [180858](races/race_20261227_180858) | pink course track (floor mat) | 3 | 17.7, 17.9, 18.1 s |
| [181835](races/race_20261227_181835) | white table board | 3 | 15.9, **15.6**, 16.5 s ([video 1](../demo/01_FPV_Demonstration.mp4)) |
| [182508](races/race_20261227_182508) | pink table mat, longer track | 2 | 26.0, 31.5 s |
| [184418](races/race_20261227_184418) | pink course track (floor mat) | 3 | 17.4, 17.5, 17.5 s |

**14 full laps in five runs, each lap under 60 s.** We looked at one picture every 0.6 s of all five runs: the car stays on the board,
follows the dashed line, and no hand touches it.

**Not verified:** these runs were not filmed from outside. The front camera does not show the wheels, so we cannot prove that no wheel touched
a side line. We tried to calculate it from the camera picture, but the method was wrong on a run that we know from an outside video, so we do not use it.

Other runs of that evening longer than 25 s:

| Run | Controller | Board | Result |
|---|---|---|---|
| [171336](races/race_20261227_171336) | frozen | white table board | 1 lap in about 44 s; outside video: **a rear wheel on or over the inner line** in both ends |
| [173943](races/race_20261227_173943) | general | second white table board | 3 laps (13.1, 15.3, 11.8 s), stopped by hand |
| [174420](races/race_20261227_174420) | frozen | pink table mat | no lap: ended at the outer edge |
| [174504](races/race_20261227_174504) | frozen | pink table mat | no lap: left the mat at about 36 s and was put back by hand |
| [174620](races/race_20261227_174620) | general | pink table mat | 2 laps (17.2, 18.3 s), stopped by hand |
| [174800](races/race_20261227_174800) | general | pink table mat | 1 lap (18.2 s), stopped by hand |
| [175023](races/race_20261227_175023) | general | pink table mat | 1 lap (21.1 s), stopped by hand |
| [180607](races/race_20261227_180607) | general, **limit 40** | pink course track (floor mat) | 2 laps, then **drove off the mat** in the third |
| [183226](races/race_20261227_183226) | general | pink course track (floor mat) | stopped after about 8 s, no lap |

One more run (`181445`, 39 s) never drove: the line was not found at the start. Another 16 recordings were shorter than 25 s (aborted starts and short tries).
In one of them (`181719`, 21 s) the frozen controller left a white floor board after about 15 s.

**What we learned:** the frozen controller is tuned to the pink course track and did not carry over to the white and pink table boards. The general controller did, at speed limit 30.

## 2. Pink course track, driven at home, 27 December 2026

Same layout as the pink track in the classroom, recorded at home. Mat of 70 x 100 cm, about 3.1 m per lap, two very tight U-turns. All eleven runs longer than 25 s, also the bad ones. The controller in `lane.py` was improved
between the runs; the last three used the same, now frozen settings.

| Run | Recorded | Pictures | First lap | Lane, judged from the phone video |
|---|---|---|---|---|
| [112651](races/race_20261227_112651) | 66.5 s | 1663 | about 65-66 s | over the inner line at both U-turns |
| [115027](races/race_20261227_115027) | 89.9 s | 2250 | about 47 s | over the inner line at both U-turns and in the last corner |
| [120807](races/race_20261227_120807) | 71.3 s | 1783 | about 66 s | slightly over the inner line at both U-turns |
| [122514](races/race_20261227_122514) | 65.1 s | 1628 | about 61-62 s | over the inner line at both U-turns |
| [124121](races/race_20261227_124121) | 63.4 s | 1586 | about 59 s | over the inner line at the second U-turn |
| [130002](races/race_20261227_130002) | 47.2 s | 1180 | no full lap | battery low; lane not judged |
| [132658](races/race_20261227_132658) | 53.8 s | 1346 | about 52 s | over the inner line at both U-turns |
| [135404](races/race_20261227_135404) | 46.3 s | 1158 | no full lap | stopped by itself: window light was taken for "not on the mat" (repaired) |
| **[141159](races/race_20261227_141159)** | 69.6 s | 1741 | **about 47 s** | **no clear crossing; a rear wheel may touch the inner line at the second U-turn** |
| **[142716](races/race_20261227_142716)** | 46.4 s | 1162 | **about 40 s** | **no crossing seen; closest about 2-4 mm (estimate)** |
| [162502](races/race_20261227_162502) | 59.9 s | 1492 | **no full lap**: about 90% in 60 s | started from the phone; not filmed from outside, so the wheels were not judged |

In 162502 the speed never went above 25% (see below).
In 142716 ([video 2](../demo/02_Autonomous_Race.mp4)) the lap itself has no visible crossing. About four seconds **after** the lap, in the next corner, a rear wheel comes
up to the inner line and may touch it.

## What is in a race folder
| File | Here in Git | Content |
|---|---|---|
| `controls.csv` | yes | `time, frame, wheel, speed`, one row for every camera picture (25 per second), plus `processed` and `line` |
| `config.json` | yes | the settings of this run |
| `result.json` | yes | laps, `off` (see below), what we saw, numbers from the CSV |
| `original.mp4` | in the release | the car's camera, nothing drawn |
| `overlay.mp4` | in the release | the same pictures with the yellow middle line, wheel and speed |

**`off` = at how many places a wheel was on or over a side line.** A number is given only when we could judge it from a video filmed from outside, and it
covers the first lap only (171336: 2 places in its one lap, on or over the inner line). **`null` = unknown**: not filmed from outside, or not clear in the video. `null` never means "no crossing". The only run with
`0` is 142716.

**Videos of all 25 runs** are in the GitHub release [race-evidence](https://github.com/Douha0208/I2SE-Ex4/releases/tag/race-evidence):
`race_<run>_original.mp4` and `race_<run>_overlay.mp4`, and all CSV, settings and result files together in `race_csv_and_results.zip`. In these copies the room
above the track is blurred because it shows people; while somebody lifts the car, the whole picture is blurred. Every picture is kept, so **picture N still belongs to CSV row N**. The unchanged files are kept by the team
and can be shown to the course staff.

Older runs of 26 December 2026, from before the controller was ready (also incomplete laps), are in the release
[track-recordings-26dec](https://github.com/Douha0208/I2SE-Ex4/releases/tag/track-recordings-26dec), blurred in the same way and without sound.

## The race started from the phone (162502)
- **Worked:** started from the phone, drove alone, and stopped by itself after 60 s.
- **No full lap.** The car's camera never shows the start picture again. At the end the car is at the beginning of the last bend. The two good runs
  were at this place after about 36 s (of 40) and 43 s (of 47). At this pace a lap would have taken about 65-67 s (estimate).
- **The 5 laps typed into the app are not laps.** The markers are 7-10 s apart. The original entry is kept unchanged in `result_from_app.json`; its
  `"off": 0` was typed too and is not a judgement of the lane. In `result.json` it is `null`.
- **Why slower?** (1) The speed was never above exactly 25%, the good runs reached 48-49%, so the slider "Highest speed" was very probably at 25
  and not 50 (the app does not store it). (2) That is the smaller part: for the same motor commands the car also moved about 1.6 times slower than in 142716.
  The battery had been empty about half an hour before, so a weak battery is likely, but it was not measured.
- **Lane:** in the car's camera it followed the dashes to the end. This does not show if a wheel touched a side line.

## Is every recording complete?
`python src/check_recording.py <folder>` really decodes both videos and counts. All 31 recordings from home and all recordings from the university evening are **VALID**:
the number of pictures in `original.mp4`, in `overlay.mp4` and rows in `controls.csv` is the same, so row N belongs to picture N.
The video length differs from the real time by at most 2.5%, because the camera does not send exactly evenly; **use the `time` column for exact times.**
A picture that the controller skipped to stay up to date is still recorded, with `processed` = 0.

The other 20 recordings from home: 15 attempts shorter than 25 s, 2 tests of the phone app in "look only" mode (no driving), and the 3 safety tests below.

## Safety tests from the phone
Wheels in the air, real car, phone on the USB cable. The team saw the wheels stop in all three tests. **The stopping times were not measured.**
The recordings only show that the program drove and then ended (`161606`, `161704`, `162122`).

| Test | Result |
|---|---|
| STOP pressed on the phone | wheels stopped |
| USB cable pulled out | wheels stopped |
| Laptop disconnected from the car's WiFi | wheels stopped |

## How we got the lap times
We look for the moment when the car's camera shows the start picture again and read the time in the CSV: about +-0.5 s, for the runs before 141159 about +-1 s.
For the university runs a small program compared the pictures, and we checked every lap by eye. For the runs at home the lane was judged picture by picture in the phone video.
When the car's body hides a wheel, its place is an estimate from the visible wheels.
