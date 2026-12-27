# Our real races, 27 December 2026

Pink practice mat, 70 x 100 cm, about 3.1 m per lap, standing start, nobody steers. All eleven runs longer than 25 s are listed, also the bad ones.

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

The last three used the same, now frozen settings, but in 162502 the speed never went above 25% (see below). The settings changed between the earlier runs.

## What is in a race folder
| File | Here in Git | Content |
|---|---|---|
| `controls.csv` | yes | `time, frame, wheel, speed`, one row for every camera picture (25 per second), plus `processed` and `line` |
| `config.json` | yes | the settings of this run |
| `result.json` | yes | laps, how often off the lane, what we saw, numbers from the CSV |
| `original.mp4` | too big | the car's camera, nothing drawn |
| `overlay.mp4` | too big | the same pictures with the yellow middle line, wheel and speed |
| `phone.mp4` | too big | filmed from outside |

The videos (about 870 MB) are kept next to the repository in `submission/races`, with a list of check sums. The original
videos show the room and people at home, so they are given only to the course staff.

## The race started from the phone (162502)
- **Worked:** started from the phone, drove alone, and stopped by itself after 60 s.
- **No full lap.** The car's camera never shows the start picture again. At the end the car is at the beginning of the last bend. The two good runs
  were at this place after about 36 s (of 40) and 43 s (of 47). At this pace a lap would have taken about 65-67 s (estimate).
- **The 5 laps typed into the app are not laps.** The markers are 7-10 s apart. The original entry is kept in `result_from_app.json`.
- **Why slower?** (1) The speed was never above exactly 25%, the good runs reached 48-49%, so the slider "Highest speed" was very probably at 25
  and not 50 (the app does not store it). (2) That is the smaller part: for the same motor commands the car also moved about 1.6 times slower than in 142716.
  The battery had been empty about half an hour before, so a weak battery is likely, but it was not measured.
- **Lane:** in the car's camera it followed the dashes to the end. This does not show if a wheel touched a side line.

## Is every recording complete?
`python src/check_recording.py <folder>` really decodes both videos and counts. All 31 recordings of 27 December are **VALID**:
the number of pictures in `original.mp4`, in `overlay.mp4` and rows in `controls.csv` is the same, so row N belongs to picture N.
The video length differs from the real time by at most 2.5%, because the camera does not send exactly evenly; **use the `time` column for exact times.**
A picture that the controller skipped to stay up to date is still recorded, with `processed` = 0.

The other 20 recordings of that day: 15 attempts shorter than 25 s, 2 tests of the phone app in "look only" mode (no driving), and the 3 safety tests below.

## Safety tests from the phone
Wheels in the air, real car, phone on the USB cable. The team saw the wheels stop in all three tests. **The stopping times were not measured.**
The recordings only show that the program drove and then ended (`161606`, `161704`, `162122`).

| Test | Result |
|---|---|
| STOP pressed on the phone | wheels stopped |
| USB cable pulled out | wheels stopped |
| Laptop disconnected from the car's WiFi | wheels stopped |

## How we got the lap times
Not with a stopwatch. We looked for the moment when the car's camera shows the start picture again and read the time in the CSV:
about +-1 s, for the last two runs about +-0.5 s. The lane was judged picture by picture in the phone video. When the car's body hides
a wheel, its place is an estimate from the visible wheels.
