# AP Music Theory — Sight Singing & Dictation Randomizer

A desktop suite for AP Music Theory teachers to generate progressive daily **Sight Singing**, **Melodic Dictation**, and **Harmonic Dictation** series—including student blank worksheets, full answer keys, peak-normalized piano audio, and ready-to-play classroom rehearsal videos.

---

## Quick Start for Teachers (No Coding Required)

### 1. Install MuseScore 4 (Free)
This app uses **MuseScore 4** behind the scenes to engrave sheet music and render piano audio.
- Download and install MuseScore 4 from: https://musescore.org/en/download

### 2. Download the App for Your Computer
Go to the **[Releases page](https://github.com/honorable1bennett/AP-Theory-Dictation-Randomizer/releases)** and download the file for your computer:

- **Mac**: Download `AP-Theory-Dictation-Randomizer-macOS.zip`
  1. Double-click the `.zip` file to unzip it.
  2. Drag **AP Theory Dictation Randomizer.app** to your **Applications** folder (optional).
  3. **First time opening**: Right-click (or Control-click) the app and choose **Open**, then click **Open** in the security dialog. *(If macOS blocks it, open System Settings → Privacy & Security and click **Open Anyway**.)*

- **Windows**: Download `AP-Theory-Dictation-Randomizer-Windows.zip`
  1. Right-click the `.zip` file and choose **Extract All...**.
  2. Open the extracted folder and double-click **AP Theory Dictation Randomizer.exe**.
  3. **First time opening**: If Windows SmartScreen appears, click **More info** → **Run anyway**.

*(Everything else—including Python and `ffmpeg` for video rendering—is already bundled inside the app!)*

---

## What It Generates

1. **Sight Singing Series**: Daily major & minor exercises scaled to any custom number of days, starting and ending on Do, progressing from stepwise quarter-note melodies to leaps, dotted rhythms, compound meter (`6/8`), random clefs, classical melodic minor, and secondary accidentals.
2. **Melodic Dictation Series**: Student blank worksheets (with clef, key, meter, and first note), full answer keys, 0 dB normalized piano MP3s (60–90 BPM), and classroom rehearsal MP4 videos (3 playings with 30-second countdowns + 2-minute answer reveal).
3. **Harmonic Dictation Series**: Progressive SATB progressions from 2-voice cadences to full AP exam prep, with softened inner-voice dynamics, expected outer-voice + Roman numeral video reveals, and full 4-voice answer keys.

---

## Running From Source (Developers)

```bash
pip install -r requirements.txt
python3 app.py
```
