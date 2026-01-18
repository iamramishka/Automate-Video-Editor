#!/usr/bin/env python3
"""
Video Pitch & Brightness Changer

A robust script to batch process video files, increasing brightness and shifting audio pitch.

Installation:
    Ensure ffmpeg is installed and valid in your system PATH.
    Python 3.6+ is required.
    No extra pip dependencies are needed (uses standard library).

Usage:
    python process_videos.py --input ./raw --output ./output
    python process_videos.py --help
"""

import argparse
import logging
import os
import sys
import subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {'.mp4', '.mov', '.mkv', '.avi', '.webm'}

def parse_args():
    parser = argparse.ArgumentParser(
        description="Batch process videos to adjust brightness and pitch shift audio."
    )
    
    parser.add_argument(
        "--input", "-i",
        type=Path,
        default=Path("./raw"),
        help="Input folder containing raw videos (default: ./raw)"
    )
    parser.add_argument(
        "--output", "-o",
        type=Path,
        default=Path("./output"),
        help="Output folder for processed videos (default: ./output)"
    )
    parser.add_argument(
        "--brightness",
        type=float,
        default=0.0,
        help="Brightness adjustment (default: 0.0)"
    )
    parser.add_argument(
        "--contrast",
        type=float,
        default=1.0,
        help="Contrast adjustment (default: 1.0)"
    )
    parser.add_argument(
        "--saturation",
        type=float,
        default=1.0,
        help="Saturation adjustment (default: 1.0)"
    )
    parser.add_argument(
        "--gamma",
        type=float,
        default=1.0,
        help="Gamma adjustment (default: 1.0)"
    )
    parser.add_argument(
        "--cinematic",
        action="store_true",
        help="Apply cinematic preset (overrides other color settings)"
    )
    parser.add_argument(
        "--pitch-semitones",
        type=float,
        default=1.0,
        help="Audio pitch shift amount in semitones (default: 1.0)"
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite existing output files"
    )
    parser.add_argument(
        "--mirror",
        action="store_true",
        help="Mirror/flip the video horizontally"
    )
    parser.add_argument(
        "--workers",
        default="auto",
        help="Number of parallel workers (default: auto)"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simulate operations without executing ffmpeg commands"
    )
    parser.add_argument(
        "--extensions",
        nargs="+",
        default=list(SUPPORTED_EXTENSIONS),
        help=f"File extensions to include (default: {', '.join(SUPPORTED_EXTENSIONS)})"
    )
    
    return parser.parse_args()

def check_ffmpeg():
    """Verify that ffmpeg is available, or find it in common locations."""
    # 1. Check PATH
    try:
        subprocess.run(
            ["ffmpeg", "-version"], 
            stdout=subprocess.PIPE, 
            stderr=subprocess.PIPE, 
            check=True
        )
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        pass

    # 2. Check specific WinGet location (fallback)
    # Search in %LOCALAPPDATA%/Microsoft/WinGet/Packages for ffmpeg*/bin/ffmpeg.exe
    local_appdata = os.environ.get("LOCALAPPDATA", "")
    known_path = Path(r"C:\Users\3PCT\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-8.0.1-full_build\bin\ffmpeg.exe")
    
    if known_path.exists():
         bin_dir = known_path.parent
         if str(bin_dir) not in os.environ["PATH"]:
             os.environ["PATH"] += os.pathsep + str(bin_dir)
             logger.info(f"Found ffmpeg at {known_path}, added to PATH.")
         return True

    if local_appdata:
        winget_dir = Path(local_appdata) / "Microsoft" / "WinGet" / "Packages"
        if winget_dir.exists():
            for path in winget_dir.rglob("ffmpeg.exe"):
                # Add directory to PATH
                bin_dir = path.parent
                if str(bin_dir) not in os.environ["PATH"]:
                    os.environ["PATH"] += os.pathsep + str(bin_dir)
                    logger.info(f"Found ffmpeg at {path}, added to PATH.")
                return True
    
    return False

def get_video_files(input_dir, extensions):
    """Recursively find all video files with matching extensions."""
    files = []
    for root, _, filenames in os.walk(input_dir):
        for filename in filenames:
            ext = os.path.splitext(filename)[1].lower()
            if ext in extensions:
                files.append(Path(root) / filename)
    return files

def get_audio_sample_rate(file_path):
    """Probe the file to get the audio sample rate using ffprobe."""
    cmd = [
        "ffprobe",
        "-v", "error",
        "-select_streams", "a:0",
        "-show_entries", "stream=sample_rate",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(file_path)
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        return int(result.stdout.strip())
    except (ValueError, subprocess.CalledProcessError):
        # Fallback or error if no audio stream found
        return None

def process_file(file_path, args, processed_count, total_count):
    """Process a single video file."""
    try:
        # 1. Determine Output Path
        rel_path = file_path.relative_to(args.input)
        output_path = args.output / rel_path
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Handle Overwrite
        if output_path.exists() and not args.overwrite:
            # Create unique name: video.mp4 -> video_1.mp4
            base = output_path.stem
            ext = output_path.suffix
            counter = 1
            while output_path.exists():
                output_path = output_path.with_name(f"{base}_{counter}{ext}")
                counter += 1

        # 2. Command Construction
        # Brightness: eq=brightness=0.08
        # Pitch: asetrate=sample_rate*r, atempo=1/r
        
        # We need sample rate for the audio filter
        sample_rate = get_audio_sample_rate(file_path)
        
        cmd = ["ffmpeg", "-y", "-i", str(file_path)]
        
        # Video Filter
        video_filters = []
        if args.mirror:
            video_filters.append("hflip")

        # Color Grading Logic
        brightness = args.brightness
        contrast = args.contrast
        saturation = args.saturation
        gamma = args.gamma

        if args.cinematic:
            # Cinematic Preset: slight contrast boost, higher saturation, slight dark push
            brightness = -0.05
            contrast = 1.15
            saturation = 1.25
            gamma = 0.95
            
        # Add eq filter if any value is non-default
        if (brightness != 0.0 or contrast != 1.0 or 
            saturation != 1.0 or gamma != 1.0):
            video_filters.append(
                f"eq=brightness={brightness}:contrast={contrast}:"
                f"saturation={saturation}:gamma={gamma}"
            )

        if video_filters:
            cmd.extend(["-vf", ",".join(video_filters)])
        else:
            cmd.extend(["-c:v", "copy"])

        # Audio Filter
        if sample_rate and args.pitch_semitones != 0:
            semitones = args.pitch_semitones
            factor = 2 ** (semitones / 12.0)
            new_rate = int(sample_rate * factor)
            tempo_factor = 1.0 / factor
            
            audio_filter = f"asetrate={new_rate},atempo={tempo_factor}"
            cmd.extend(["-af", audio_filter])
            # We typically want to re-encode audio if filtering
            cmd.extend(["-c:a", "aac", "-b:a", "192k"])
        else:
            cmd.extend(["-c:a", "copy"])

        # Codec settings (if re-encoding video)
        if video_filters:
            cmd.extend(["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p"])

        cmd.append(str(output_path))

        # 3. Execution
        if args.dry_run:
            logger.info(f"[DRY-RUN] Would process: {file_path.name} -> {output_path.name}")
            logger.debug(f"Command: {' '.join(cmd)}")
            return True, file_path

        logger.info(f"Processing ({processed_count}/{total_count}): {file_path.name}")
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True)
        return True, file_path

    except subprocess.CalledProcessError as e:
        logger.error(f"Failed to process {file_path.name}: {e.stderr.decode().strip()}")
        return False, file_path
    except Exception as e:
        logger.error(f"Error processing {file_path.name}: {str(e)}")
        return False, file_path

def main():
    args = parse_args()
    
    # 1. Validation
    if not args.input.exists():
        logger.error(f"Input directory not found: {args.input}")
        sys.exit(1)
        
    if not check_ffmpeg():
        logger.error("ffmpeg not found! Please install ffmpeg and add it to your PATH.")
        sys.exit(1)

    # 2. Setup
    args.output.mkdir(parents=True, exist_ok=True)
    
    logger.info(f"Starting video processing...")
    logger.info(f"Input: {args.input}")
    logger.info(f"Output: {args.output}")
    logger.info(f"Mirror Flip: {'Yes' if args.mirror else 'No'}")
    if args.cinematic:
        logger.info("Color Grade: Cinematic Preset")
    else:
        logger.info(f"Color Grade: B={args.brightness}, C={args.contrast}, S={args.saturation}, G={args.gamma}")
    logger.info(f"Pitch Shift: {args.pitch_semitones} semitones")
    
    if args.dry_run:
        logger.info("--- DRY RUN MODE: No files will be processed ---")

    files = get_video_files(args.input, set(args.extensions))
    if not files:
        logger.warning("No video files found in the input directory.")
        sys.exit(0)
        
    logger.info(f"Found {len(files)} video files.")

    # 3. Processing
    max_workers = args.workers
    if max_workers == "auto":
        max_workers = os.cpu_count()
    else:
        max_workers = int(max_workers)
        
    success_count = 0
    fail_count = 0
    
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        # Submit all tasks
        futures = {
            executor.submit(process_file, f, args, i+1, len(files)): f 
            for i, f in enumerate(files)
        }
        
        for future in as_completed(futures):
            success, _ = future.result()
            if success:
                success_count += 1
            else:
                fail_count += 1

    logger.info("-" * 40)
    logger.info("Processing Complete")
    logger.info(f"Total: {len(files)}")
    logger.info(f"Success: {success_count}")
    logger.info(f"Failed: {fail_count}")

if __name__ == "__main__":
    main()
