from pathlib import Path
import logging
import tempfile

from app.services.storage import get_storage
from moviepy import VideoFileClip, concatenate_videoclips


class VideoAssemblyError(Exception):
    """Raised when video clips cannot be assembled."""


class VideoAssemblyService:
    """Assemble generated scene clips into a final MP4 video."""

    def __init__(self):
        # MoviePy/ffmpeg require a local output path. Keep this workspace
        # temporary; the completed MP4 is uploaded to the configured backend.
        self.output_dir = Path(tempfile.mkdtemp(prefix="cinemor-video-assembly-"))
        self.storage = get_storage()

    def assemble(
        self,
        clip_paths: list[str | Path],
        output_filename: str,
        *,
        fps: int = 24,
        resolution: tuple[int, int] = (1280, 720),
        crossfade: float = 0.25,
        trim_silence: bool = False,
    ) -> Path:
        """
        Concatenate scene clips in the supplied storyboard order.

        Existing source clips are never modified.
        Audio tracks are retained when present in the source clips.

        The clips are joined with ffmpeg (app/services/clip_joiner.py): same size without stretching, same frame
        rate and sound format, a short crossfade of picture and sound at every join instead of a hard cut, and even
        loudness; `trim_silence` also cuts the quiet start and end of each clip (speech). If that fails for any
        reason, the clips are joined the old way (moviepy, plain cuts).
        """
        if not clip_paths:
            raise VideoAssemblyError("No scene clips were provided.")

        if Path(output_filename).name != output_filename:
            raise ValueError("output_filename must be a filename only.")

        if not output_filename.lower().endswith(".mp4"):
            raise ValueError("The output filename must end in .mp4.")

        if fps <= 0:
            raise ValueError("fps must be greater than zero.")

        width, height = resolution
        if width <= 0 or height <= 0:
            raise ValueError("Resolution dimensions must be positive.")

        paths = [Path(path).resolve() for path in clip_paths]

        missing = [str(path) for path in paths if not path.is_file()]
        if missing:
            raise VideoAssemblyError(
                f"Scene clip files were not found: {missing}"
            )

        # Prefer the existing ffmpeg joiner. It retains the established
        # crossfade/normalization behavior. If it fails, use MoviePy below.
        if Path(output_filename).name == output_filename:
            try:
                from app.services import clip_joiner

                smooth_output = clip_joiner.join(
                    paths,
                    self.output_dir / output_filename,
                    size=resolution,
                    fps=fps,
                    crossfade=crossfade,
                    trim_silence=trim_silence,
                )
                if smooth_output.is_file() and smooth_output.stat().st_size > 0:
                    self.storage.save(output_filename, smooth_output.read_bytes())
                    return smooth_output
            except Exception:  # noqa: BLE001 - fall back to the plain join below
                logging.getLogger(__name__).warning(
                    "Smooth join failed; joining with plain cuts", exc_info=True
                )

        clips = []
        final_clip = None

        try:
            for path in paths:
                clip = VideoFileClip(str(path))

                if clip.duration is None or clip.duration <= 0:
                    clip.close()
                    raise VideoAssemblyError(
                        f"Invalid or empty video clip: {path.name}"
                    )

                # Normalize dimensions for a consistent output.
                # This stretches frames to the target aspect ratio.
                clip = clip.resized(new_size=(width, height))
                clips.append(clip)

            final_clip = concatenate_videoclips(
                clips,
                method="compose",
                padding=0,
            )

            output_path = self.output_dir / output_filename

            final_clip.write_videofile(
                str(output_path),
                fps=fps,
                codec="libx264",
                audio_codec="aac",
                preset="medium",
                logger="bar",
            )

            if not output_path.is_file() or output_path.stat().st_size == 0:
                raise VideoAssemblyError(
                    "The final video was not created successfully."
                )

            # Preserve the filename as the storage key. VideoGenerationService
            # persists output_path relative to output_dir, so this keeps the
            # existing database key format unchanged.
            self.storage.save(output_filename, output_path.read_bytes())
            return output_path

        except VideoAssemblyError:
            raise
        except Exception as exc:
            raise VideoAssemblyError(
                f"Video assembly failed: {exc}"
            ) from exc
        finally:
            if final_clip is not None:
                final_clip.close()

            for clip in clips:
                try:
                    clip.close()
                except Exception:
                    pass