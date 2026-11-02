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
import shutil
import subprocess
import tempfile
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


_SHORT_SIDE = {"480p": 480, "720p": 720, "768p": 768, "1080p": 1080, "2K": 1440, "4K": 2160}


def frame_size(ratio: str | None, resolution: str | None) -> tuple[int, int]:
    """The output size for a ratio and a chosen resolution (its short side), so a 1080p video stays 1080p."""
    short = _SHORT_SIDE.get(resolution or "", 720)
    try:
        w, h = (float(x) for x in (ratio or "16:9").split(":"))
    except ValueError:
        w, h = 16.0, 9.0
    if w >= h:
        width, height = round(short * w / h), short
    else:
        width, height = short, round(short * h / w)
    return width - width % 2, height - height % 2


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
    """
    Join `clips` (in order) into `output` (MP4, H.264 + AAC).

    Low on memory, so it fits a small server (Render's 512 MB instances): instead of one ffmpeg run that opens every
    clip at once (which held ~2 GB for six 1080p clips and got the server killed), it works piece by piece:
      1. each clip's middle part is made on its own (one clip open at a time);
      2. each crossfade is made from only the last moment of one clip and the first moment of the next;
      3. the pieces are put one after the other without re-encoding the picture, and the sound's loudness is
         evened out once over the whole video.
    Every piece is a whole number of frames long, with sound of exactly the same length, so picture and sound
    stay in step across the whole video.
    """
    if not clips:
        raise ClipJoinError("No clips to join.")
    width, height = size
    width -= width % 2
    height -= height % 2

    spans: list[tuple[float, int, bool]] = []  # (where it starts, length in frames, has sound)
    for i, clip in enumerate(clips):
        duration, has_audio = probe(clip)
        start, end = speech_bounds(clip, duration) if trim_silence and has_audio else (0.0, duration)
        if trim_lead and i == 0 and has_audio and not trim_silence:
            # only the quiet lead-in of the very first clip (at most 1.2 s), the rest is kept as made
            start = min(speech_bounds(clip, duration)[0], 1.2)
        spans.append((start, max(1, int(round((end - start) * fps))), has_audio))

    n = len(spans)
    shortest = min(frames for _, frames, _ in spans)
    fade_frames = int(round(max(0.0, min(crossfade, shortest / fps / 3)) * fps)) if n > 1 else 0
    fade = fade_frames / fps

    picture = (
        f"scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black,"
        f"setsar=1,fps={fps},format=yuv420p,settb=AVTB"
    )
    sound = "aresample=48000,aformat=sample_fmts=s16:channel_layouts=stereo"
    # one encoding thread and a short look-ahead: ~250 MB at 1080p instead of ~500 MB, at the same quality setting
    encode = ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-threads", "1", "-x264-params", "rc-lookahead=10", "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le"]

    def video_of(index: int, label: str, frames: int) -> str:
        # padded with its last frame, then cut to exactly `frames`
        return f"[{index}:v]{picture},tpad=stop_mode=clone:stop_duration=1,trim=end_frame={frames},setpts=PTS-STARTPTS[{label}]"

    def audio_of(index: int, has_audio: bool, label: str, seconds: float) -> str:
        if has_audio:
            return f"[{index}:a]{sound},apad,atrim=end={seconds:.6f},asetpts=PTS-STARTPTS[{label}]"
        return f"anullsrc=r=48000:cl=stereo,aformat=sample_fmts=s16,atrim=end={seconds:.6f},asetpts=PTS-STARTPTS[{label}]"

    def make(args: list[str], target: Path) -> Path:
        result = _run(["-y", "-filter_threads", "1", *args, *encode, str(target)])
        if result.returncode != 0 or not target.is_file() or target.stat().st_size == 0:
            tail = (result.stderr or "").strip().splitlines()[-3:]
            raise ClipJoinError("Joining the clips failed: " + " | ".join(tail))
        return target

    output.parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix=f".{output.stem}-join-", dir=output.parent))
    try:
        pieces: list[Path] = []
        for i, (start, frames, has_audio) in enumerate(spans):
            head = fade_frames if i > 0 else 0
            tail = fade_frames if i < n - 1 else 0
            body = frames - head - tail
            if body > 0:
                begin = start + head / fps
                seconds = body / fps
                pieces.append(
                    make(
                        [
                            "-ss", f"{begin:.3f}", "-t", f"{seconds + 1:.3f}", "-i", str(clips[i]),
                            "-filter_complex", ";".join([video_of(0, "v", body), audio_of(0, has_audio, "a", seconds)]),
                            "-map", "[v]", "-map", "[a]",
                        ],
                        work / f"{len(pieces):03d}.mkv",
                    )
                )
            if tail:
                # the crossfade into the next clip: the last `fade` of this one over the first `fade` of the next
                nxt_start, _, nxt_audio = spans[i + 1]
                begin = start + (frames - fade_frames) / fps
                chains = [
                    video_of(0, "va", fade_frames),
                    video_of(1, "vb", fade_frames),
                    f"[va][vb]xfade=transition=fade:duration={fade:.6f}:offset=0[v]",
                    audio_of(0, has_audio, "aa", fade),
                    audio_of(1, nxt_audio, "ab", fade),
                    f"[aa][ab]acrossfade=d={fade:.6f}:c1=tri:c2=tri[a]",
                ]
                pieces.append(
                    make(
                        [
                            "-ss", f"{begin:.3f}", "-t", f"{fade + 1:.3f}", "-i", str(clips[i]),
                            "-ss", f"{nxt_start:.3f}", "-t", f"{fade + 1:.3f}", "-i", str(clips[i + 1]),
                            "-filter_complex", ";".join(chains),
                            "-map", "[v]", "-map", "[a]",
                        ],
                        work / f"{len(pieces):03d}.mkv",
                    )
                )

        listing = work / "pieces.txt"
        listing.write_text("".join(f"file '{piece.as_posix()}'\n" for piece in pieces), encoding="utf-8")
        loudness = ["-af", "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000"] if normalize_loudness else []
        result = _run(
            [
                "-y", "-f", "concat", "-safe", "0", "-i", str(listing),
                "-map", "0:v", "-map", "0:a",
                "-c:v", "copy",
                *loudness,
                "-c:a", "aac", "-b:a", "160k",
                "-movflags", "+faststart",
                str(output),
            ]
        )
        if result.returncode != 0 or not output.is_file() or output.stat().st_size == 0:
            tail = (result.stderr or "").strip().splitlines()[-3:]
            raise ClipJoinError("Joining the clips failed: " + " | ".join(tail))
        return output
    finally:
        shutil.rmtree(work, ignore_errors=True)
