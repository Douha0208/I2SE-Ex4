<div dir="rtl">

# מטלה 4 – The Amazing Race: איפה אנחנו עומדות

**עודכן: 27.12.2026.** ענף: `race-pink-track`. הדף הקודם (24.12, התקנה ומדידות מפורטות): [HANDOFF_24DEC.md](HANDOFF_24DEC.md).

> **המרוץ: יום שני, 28.12, בניין 58, קומה 3.** לפי ההרצאה, בלי הגעה אין ציון.

## בקצרה
- ✅ המכונית השלימה לבד הקפה שלמה ב**כ-47 שניות** (27.12, נסיעה `race_20261227_141159`, המשטח הוורוד שלנו).
- ⚠️ לא נראית חציית קו ברורה. בעיקול ה-U השני ייתכן שגלגל אחורי **נוגע** לרגע בקו הפנימי. הגלגל מוסתר בסרטון.
- ✅ נסיעה שנייה עם אותן הגדרות (`race_20261227_142716`): **כ-40 שניות**, לא נראית חציית קו.
- 🔒 הבקר **מוקפא**. לא משנים אותו בלי בעיה שרואים בהקלטה. הדבר הבא: הקפה שלמה שמתחילה מהטלפון, עם סוללה מלאה ומהירות 50.

## ✅ מה מוכן
| נושא | מצב |
|---|---|
| זיהוי המקווקו, הגה ומהירות | עובד על המכונית |
| סיבוב ראשון והקו הישר אחריו | עובד ברוב הנסיעות. **לא לשנות** |
| עצירות בטיחות (רווח, ניתוק WiFi, תוכנה שנתקעה) | נבדקו על המכונית, גלגלים באוויר |
| הקלטה של כל נסיעה: וידאו, וידאו עם סימונים, CSV | עובד |
| חלון חי עם שעון. Enter = סוף הקפה | עובד. ספירת ההקפות עוד לא נוסתה בנסיעה |
| סימולטור, אימון ו-benchmark | עובד |
| אפליקציית טלפון | עובדת בטלפון אמיתי בכבל USB: מצלמה חיה וסימולטור. העצירות נבדקו עם גלגלים באוויר (כפתור STOP, ניתוק כבל, ניתוק WiFi); הזמן לא נמדד. מרוץ של 60 שניות מהטלפון עבד ונעצר לבד, אבל הגיע רק לכ-90% מהקפה. [הוראות](PHONE_APP.md) |
| מרוץ רשמי של 60 שניות | `./go.sh race` |
| סרטון הדגמה, 50 שניות | [demo_video.mp4](demo_video.mp4) |
| בדיקות אוטומטיות | כולן עוברות |
| מסמכים: SRS, סקירת סימולטורים, אסטרטגיית בדיקות, הערות מההרצאות | כתובים |

## ❌ מה חסר (לפי סדר חשיבות)
1. **לחזור על ההקפה כמה פעמים, ולצלם את עיקול ה-U השני מהצד הפנימי** ([issue 1](https://github.com/Douha0208/I2SE-Ex4/issues/1)).
2. **ניסיון על לוח של המרוץ.** לפי ההרצאה הוא לבן או ורוד, עד גודל A0. נסענו רק על המשטח הוורוד שלנו.
3. **עוד 3 נסיעות טובות עם ההגדרות המוקפאות** (סרטון ההדגמה מוכן) ([issue 2](https://github.com/Douha0208/I2SE-Ex4/issues/2)).
4. **הקפה שלמה שמתחילה מהטלפון.** העצירות כבר נבדקו עם גלגלים באוויר ([issue 3](https://github.com/Douha0208/I2SE-Ex4/issues/3)).
5. להשלים את התוצאות ב-README וב-SRS אחרי הנסיעות הנוספות. ליום ההדגמה: [DEMO_CHECKLIST.md](DEMO_CHECKLIST.md).
6. להעביר את הענף `race-pink-track` ל-`main`. כרגע ב-`main` יש רק גרסה ישנה.

## 👉 הצעד הבא
צריך את המכונית ואת המשטח.

**1. התקנה** (פעם אחת, עם אינטרנט רגיל). ב-Ubuntu:

</div>

```bash
sudo apt update && sudo apt install -y git python3-venv libsm6 libice6 libgl1 libglib2.0-0 libxkbcommon-x11-0 libfontconfig1
```
```bash
git clone -b race-pink-track https://github.com/Douha0208/I2SE-Ex4.git ~/I2SE-Race
```
```bash
cd ~/I2SE-Race && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && ./go.sh test
```

<div dir="rtl">

מי שכבר יש לה את הפרויקט: `git fetch`, `git checkout race-pink-track`, `git pull`.

**2.** לטעון את הסוללה. להתחבר ל-WiFi של המכונית (`WL_FPV_CAR_...`).

**3. במחשב חדש, קודם כול:** גלגלים באוויר, ולהריץ `./go.sh stops`. כל 5 הבדיקות חייבות להצליח.

**4.** לשים את המכונית בעיגול האדום, המקווקו מתחת לאמצע שלה, **האף אל התנור והחלון**. בכיוון ההפוך היא לא יכולה לעבור את עיקולי ה-U.

![מיקום ההתחלה](images/start_position.jpg)

![מה המצלמה צריכה לראות](images/start_camera_view.jpg)

**5.** 3 נסיעות מאותו מקום, ולצלם מלמעלה:

</div>

```bash
cd ~/I2SE-Race && ./go.sh race
```
Windows PowerShell:
```powershell
.\go race
```

<div dir="rtl">

עצירה: ללחוץ על חלון המצלמה ואז **רווח**, או Ctrl+C. ב-Enter מסמנים סוף הקפה.

`FAST_VIDEO=1` מקטין את העיכוב מכ-0.55 שניות לכ-0.28–0.38 (נמדד במחשב של דוחא, ב-Ubuntu). במחשב אחר כדאי למדוד: `FAST_VIDEO=1 ./go.sh delay`.

## 📏 מה נמדד על המכונית
| מה | ערך |
|---|---|
| הגה ישר | 110 (לא 128) |
| גז שבו היא מתחילה לזוז | בערך 144–150 |
| קוטר סיבוב בהגה מלא | ימינה 24 ס"מ, שמאלה 40 ס"מ |
| גובה המצלמה | 3 ס"מ |
| מרחק מתחילת קו מקווקו לתחילת הבא | 5.8 ס"מ |
| קצב סיבוב בעיקול U, במהירות נמוכה | בערך 10–20 מעלות בשנייה. היא כמעט נעצרת |

כל הערכים נמצאים ב-`config.json` עם הסבר.

## 🧠 מה למדנו
- **אותו מקום ואותו כיוון בכל נסיעה.** אחרת אי אפשר להשוות.
- ב-U המכונית עומדת לרוחב, והקו המקווקו נראה ארוך. הקוד חשב שזה קו שוליים ונעצר. תוקן (`wide_dash`).
- `edge_lock` נוסה והזיק לסיבוב הראשון. **להשאיר 0.**
- `predict_frames` נוסה ולא עזר. להשאיר 0.
- לשנות דבר אחד בכל פעם, ולבדוק אותו על ההקלטות לפני שנוסעים.

## 🎥 הקלטות
6 נסיעות ו-2 סרטונים מלמעלה נמצאים ב-[Releases](https://github.com/Douha0208/I2SE-Ex4/releases/tag/track-recordings-26dec). לפתוח כל קובץ zip בתוך התיקייה `output/`. שאר ההקלטות נמצאות רק במחשב של דוחא.

| נסיעה | מה קרה |
|---|---|
| `053722` | הגיעה לבערך 85% מהמסלול |
| `175826`, `175912` | סיבוב ראשון טוב, נעצרה ב-U הראשון |
| `182007` | נעצרה ב-U הראשון |
| `182048` | **הקפה שלמה**, עם יציאות מהנתיב |
| `182233` | הנסיעה היחידה עם `FAST_VIDEO=1`. ההגה קפץ שמאלה ב-U (תוקן) |

</div>

## For Claude (start here)
- Real car = the small WLtoys FPV RC car. Branch `race-pink-track`; explain to the students in simple Hebrew, one step at a time, with exact commands.
- **Do not change the first bend.** After every change to `src/lane.py` or `config.json`, run `tools/compare_commands.py HEAD output/race_...` on the recordings: the commands up to the end of the first bend must stay the same.
- They want: follow the dashed line everywhere, slow in bends, speed up gradually after them, a whole lap back to the start. No new track. With every drive request, show the start photo above.
- Last change: U-turns on the outer side of the lane, and no false off-mat stop in window light. Driven twice (run 141159 about 47 s, run 142716 about 40 s). Frozen (git tag `race-frozen-27dec`): change it only for a problem seen in a recording. Code: `Controller.u_turn()`, `hold_turn()`, `line_across()` in `src/lane.py`; settings `u_turn_deg`, `hold_turn_s`, `wide_dash`.
- These rules only work for **right** U-turns. The car turns left with a 40 cm circle and cannot make the left ones.
- A replay is open loop: it shows the decision on the same pictures, not where the car would have gone.
- After a drive: read `output/race_*/controls.csv` and look at `overlay.mp4` around the moment the line is lost.
- Simulator: standard tracks pass. On extra tight U-turns (`tools/u_turn_sim.py`, radius 12.5-18 cm) all runs finished a lap, but some left the lane for a moment.
- Tests: `./go.sh test`, about 3 minutes. What the lecturer asked for: [LECTURE_NOTES.md](LECTURE_NOTES.md).
