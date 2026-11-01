"""
Joining generated clips into one smooth video, with ffmpeg (the binary that ships with moviepy's imageio-ffmpeg,
so it works wherever moviepy works, Render included).

What it does that a plain cut does not:
- every clip is brought to the same size (fitted inside the frame, never stretched), frame rate and sound format,
  so nothing stutters or clicks at a join;
- `trim_silence`: the quiet start and end of each clip is cut away (speech clips: an avatar talking), so the words
  run on without a gap;
- `crossfade`: the clips overlap for a moment, picture and sound, instead of a hard cut;
- the loudness of the whole video is evened out once at the end.

`last_frame(clip)` gives a clip's final picture, so the next clip can start from exactly where this one stopped.
If anything here fails, callers fall back to their old joiner.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path


class ClipJoinError(Exception):
    """The clips could not be joined."""


def _ffmpeg() -> str:
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # noqa: BLE001 - fall back to one on the PATH
        return "ffmpeg"


def _run(args: list[str], timeout: int = 900) -> subprocess.CompletedProcess:
    return subprocess.run([_ffmpeg(), "-hide_banner", "-nostdin", *args], capture_output=True, text=True, timeout=timeout)


def probe(path: Path) -> tuple[float, bool]:
    """(duration in seconds, has a sound track)."""
    out = _run(["-i", str(path)], timeout=60).stderr
    m = re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", out)
    if not m:
        raise ClipJoinError(f"Could not read {path.name}.")
    duration = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    return duration, bool(re.search(r"Stream #.*Audio:", out))


def speech_bounds(path: Path, duration: float, *, pad: float = 0.08, noise_db: int = -38) -> tuple[float, float]:
    """Where the sound in a clip starts and ends (quiet lead-in / tail cut away, `pad` seconds kept)."""
    out = _run(["-i", str(path), "-af", f"silencedetect=n={noise_db}dB:d=0.15", "-vn", "-f", "null", "-"], timeout=120).stderr
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", out)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", out)]
    start, end = 0.0, duration
    # quiet at the very beginning
    if starts and starts[0] <= 0.05 and ends:
        start = max(0.0, ends[0] - pad)
    # quiet running to the very end
    if len(starts) > len(ends) or (starts and ends and starts[-1] > ends[-1]):
        end = min(duration, starts[-1] + pad)
    elif starts and ends and abs(ends[-1] - duration) < 0.1:
        end = min(duration, starts[-1] + pad)
    if end - start < 0.5:  # nothing sensible found: keep the clip whole
        return 0.0, duration
    return round(start, 3), round(end, 3)


def last_frame(path: Path, out: Path) -> Path:
    """The final picture of a clip, as a PNG."""
    result = _run(["-y", "-sseof", "-0.12", "-i", str(path), "-frames:v", "1", "-update", "1", str(out)], timeout=120)
    if result.returncode != 0 or not out.is_file() or out.stat().st_size == 0:
        result = _run(["-y", "-sseof", "-0.5", "-i", str(path), "-frames:v", "1", "-update", "1", str(out)], timeout=120)
    if not out.is_file() or out.stat().st_size == 0:
        raise ClipJoinError("Could not read the last frame of a clip.")
    return out


def join(
    clips: list[Path],
    output: Path,
    *,
    size: tuple[int, int] = (1280, 720),
    fps: int = 24,
    crossfade: float = 0.2,
    trim_silence: bool = False,
    trim_lead: bool = False,
    normalize_loudness: bool = True,
) -> Path:
    """Join `clips` (in order) into `output` (MP4, H.264 + AAC)."""
    if not clips:
        raise ClipJoinError("No clips to join.")
    width, height = size
    width -= width % 2
    height -= height % 2

    inputs: list[str] = []
    parts: list[tuple[float, bool]] = []  # (length after trimming, has sound)
    for i, clip in enumerate(clips):
        duration, has_audio = probe(clip)
        start, end = speech_bounds(clip, duration) if trim_silence and has_audio else (0.0, duration)
        if trim_lead and i == 0 and has_audio and not trim_silence:
            # only the quiet lead-in of the very first clip (at most 1.2 s), the rest is kept as made
            start = min(speech_bounds(clip, duration)[0], 1.2)
        inputs += ["-ss", f"{start:.3f}", "-to", f"{end:.3f}", "-i", str(clip)]
        parts.append((end - start, has_audio))

    n = len(clips)
    shortest = min(length for length, _ in parts)
    fade = max(0.0, min(crossfade, shortest / 3)) if n > 1 else 0.0

    chains: list[str] = []
    for i, (length, has_audio) in enumerate(parts):
        chains.append(
            f"[{i}:v]scale={width}:{height}:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,fps={fps},format=yuv420p,"
            f"settb=AVTB,setpts=PTS-STARTPTS[v{i}]"
        )
        if has_audio:
            chains.append(f"[{i}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,asetpts=PTS-STARTPTS[a{i}]")
        else:
            chains.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{length:.3f},asetpts=PTS-STARTPTS[a{i}]")

    video, audio = "[v0]", "[a0]"
    offset = parts[0][0]
    for i in range(1, n):
        if fade > 0:
            offset -= fade
            chains.append(f"{video}[v{i}]xfade=transition=fade:duration={fade:.3f}:offset={offset:.3f}[vx{i}]")
            chains.append(f"{audio}[a{i}]acrossfade=d={fade:.3f}:c1=tri:c2=tri[ax{i}]")
        else:
            chains.append(f"{video}[v{i}]concat=n=2:v=1:a=0[vx{i}]")
            chains.append(f"{audio}[a{i}]concat=n=2:v=0:a=1[ax{i}]")
        video, audio = f"[vx{i}]", f"[ax{i}]"
        offset += parts[i][0]
    if normalize_loudness:
        chains.append(f"{audio}loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[aout]")
        audio = "[aout]"

    output.parent.mkdir(parents=True, exist_ok=True)
    result = _run(
        [
            "-y",
            *inputs,
            "-filter_complex",
            ";".join(chains),
            "-map",
            video,
            "-map",
            audio,
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "20",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "160k",
            "-movflags",
            "+faststart",
            str(output),
        ]
    )
    if result.returncode != 0 or not output.is_file() or output.stat().st_size == 0:
        tail = (result.stderr or "").strip().splitlines()[-3:]
        raise ClipJoinError("Joining the clips failed: " + " | ".join(tail))
    return output