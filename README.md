# Video Pitch & Color Grader

A robust Python script to batch process video files, offering advanced color grading ("cinematic" look), audio pitch shifting, and more.

## Features

- **Cinematic Color Grading**: One-click preset for a cinematic deep-color look.
- **Manual Color Control**: Fine-tune Brightness, Contrast, Saturation, and Gamma.
- **Audio Pitch Shifting**: Change audio pitch without altering video speed.
- **Mirror Flip**: Horizontally flip videos (great for webcam/selfie footage).
- **Batch Processing**: Recursively processes entire directories of videos.
- **Parallel Execution**: Uses multi-threading for fast batch operations.
- **Smart Output**: Preserves folder structure and prevents accidental overwrites.

## Installation

1.  **Python 3.6+** is required.
2.  **FFmpeg** must be installed and added to your system PATH.
    -   *Windows*: `winget install Gyan.FFmpeg` or download from [ffmpeg.org](https://ffmpeg.org/download.html).
    -   *Mac*: `brew install ffmpeg`
    -   *Linux*: `sudo apt install ffmpeg`

## Usage

Place your raw videos in a folder (default: `./raw`) and run:

```bash
# Basic run (Process all videos in ./raw and save to ./output)
python process_videos.py
```

### Cinematic Mode (Recommended)
Apply a pre-tuned cinematic look (Contrast boost, Saturation boost, Gamma correction) and flip the video:

```bash
python process_videos.py --cinematic --mirror
```

### Manual Control
Customize specific parameters:

```bash
python process_videos.py --contrast 1.2 --saturation 1.3 --brightness -0.05 --pitch-semitones -2.0
```

## Command Line Arguments

| Argument | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `--input`, `-i` | Path | `./raw` | Input folder containing videos. |
| `--output`, `-o` | Path | `./output` | Output folder for processed files. |
| `--cinematic` | Flag | Off | **Auto-Grade**. Applies cinematic preset (C=1.15, S=1.25, G=0.95, B=-0.05). |
| `--mirror` | Flag | Off | Horizontally flip the video. |
| `--brightness` | Float | `0.0` | Adjust brightness (e.g., `-0.1` to `0.1`). |
| `--contrast` | Float | `1.0` | Adjust contrast. |
| `--saturation` | Float | `1.0` | Adjust color saturation. |
| `--gamma` | Float | `1.0` | Adjust gamma correction. |
| `--pitch-semitones` | Float | `1.0` | Audio pitch shift in semitones. |
| `--overwrite` | Flag | Off | Overwrite existing output files. |
| `--workers` | Int | Auto | Number of parallel processing threads. |
