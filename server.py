"""
YouTube Transcriptor MCP Server

Exposes YouTube transcript fetching as MCP tools that can be invoked
by an AI assistant (e.g. GitHub Copilot, Claude Desktop).
"""

import html
import re
import sys
import unicodedata
from pathlib import Path

try:
    import requests as _requests
except ImportError:
    _requests = None

from mcp.server.fastmcp import FastMCP
from youtube_transcript_api import (
    YouTubeTranscriptApi,
    NoTranscriptFound,
    TranscriptsDisabled,
)

mcp = FastMCP("mcp-youtube-transcript")

# ---------------------------------------------------------------------------
# Helpers (shared with youtube_transcript.py CLI)
# ---------------------------------------------------------------------------

_ENGLISH_CODES = ["en", "en-US", "en-GB", "en-CA", "en-AU", "en-IE", "en-IN"]


def extract_video_id(url: str) -> str:
    """Extract YouTube video ID from various URL formats."""
    patterns = [
        r"(?:v=|\/)([0-9A-Za-z_-]{11})(?:[&?]|$)",
        r"youtu\.be\/([0-9A-Za-z_-]{11})",
        r"embed\/([0-9A-Za-z_-]{11})",
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    bare = url.strip()
    if re.match(r'^[0-9A-Za-z_-]{11}$', bare):
        return bare
    raise ValueError(f"Could not extract a YouTube video ID from: {url!r}")


def fetch_video_title(video_id: str) -> str:
    """Fetch the video title from the YouTube watch page (best-effort)."""
    if _requests is None:
        return video_id
    try:
        url = f"https://www.youtube.com/watch?v={video_id}"
        headers = {"User-Agent": "Mozilla/5.0"}
        resp = _requests.get(url, headers=headers, timeout=10)
        resp.raise_for_status()
        m = re.search(r"<title>(.+?) - YouTube</title>", resp.text)
        if m:
            return m.group(1)
        m = re.search(r'"title":\s*{\s*"runs":\s*\[\s*{\s*"text":\s*"([^"]+)"', resp.text)
        if m:
            return m.group(1)
    except Exception as exc:
        print(f"Warning: could not fetch title for {video_id!r}: {exc}", file=sys.stderr)
    return video_id


def sanitize_filename(title: str) -> str:
    """Produce a safe ASCII filename from a video title."""
    title = html.unescape(title)
    title = unicodedata.normalize("NFKD", title)
    title = title.encode("ascii", "ignore").decode("ascii")
    title = re.sub(r"\s+", "_", title)
    title = re.sub(r"[^\w\-_.]", "", title)
    title = re.sub(r"_+", "_", title)
    return title.strip("_") or "transcript"


def _pick_transcript(transcript_list, preferred_languages):
    """Choose the best transcript from a TranscriptList."""
    all_codes = [t.language_code for t in transcript_list]

    if preferred_languages:
        try:
            return transcript_list.find_transcript(preferred_languages)
        except NoTranscriptFound:
            pass

    try:
        return transcript_list.find_manually_created_transcript(_ENGLISH_CODES)
    except NoTranscriptFound:
        pass
    try:
        return transcript_list.find_generated_transcript(_ENGLISH_CODES)
    except NoTranscriptFound:
        pass
    try:
        return transcript_list.find_manually_created_transcript(all_codes)
    except NoTranscriptFound:
        pass
    try:
        return transcript_list.find_generated_transcript(all_codes)
    except NoTranscriptFound:
        pass

    return next(iter(transcript_list))


def _fetch_transcript(video_id: str, languages: list[str] | None = None):
    """
    Fetch transcript entries for a video.
    Returns (entries, language_name, language_code).
    Supports both newer and older youtube-transcript-api shapes.
    """
    list_fn = getattr(YouTubeTranscriptApi, "list_transcripts", None)
    if callable(list_fn):
        tlist = list_fn(video_id)
        t = _pick_transcript(tlist, languages)
        entries = t.fetch()
        return entries, getattr(t, "language", "unknown"), getattr(t, "language_code", "unknown")

    try:
        api = YouTubeTranscriptApi()
    except Exception:
        api = None

    if api is not None and hasattr(api, "list"):
        tlist = api.list(video_id)
        t = _pick_transcript(tlist, languages)
        entries = t.fetch()
        return entries, getattr(t, "language", "unknown"), getattr(t, "language_code", "unknown")

    if api is not None and hasattr(api, "fetch"):
        if languages:
            fetched = api.fetch(video_id, languages=languages)
            lang_code = languages[0] if languages else "unknown"
        else:
            fetched = api.fetch(video_id)
            lang_code = "unknown"
        return list(fetched), lang_code, lang_code

    raise RuntimeError("Installed youtube-transcript-api has an unsupported API shape")


def _apply_language_prefix(content: str, lang_code: str) -> str:
    """Prepend a language note when the transcript is not in English."""
    if lang_code.split("-")[0].lower() != "en":
        return f"[Transcript language: {lang_code}]\n\n" + content
    return content


def _format_transcript(entries, include_timestamps: bool = True) -> str:
    """Format transcript entries into a readable string."""
    lines = []
    for entry in entries:
        if hasattr(entry, "text"):
            text = entry.text.strip()
            start = entry.start
        else:
            text = entry["text"].strip()
            start = entry["start"]
        if not text:
            continue
        if include_timestamps:
            minutes = int(start // 60)
            seconds = int(start % 60)
            lines.append(f"[{minutes:02d}:{seconds:02d}] {text}")
        else:
            lines.append(text)
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# MCP Tools
# ---------------------------------------------------------------------------


@mcp.tool()
def get_transcript(
    url: str,
    include_timestamps: bool = True,
    languages: list[str] | None = None,
) -> str:
    """
    Fetch the transcript of a YouTube video and return it as a string.

    Use this tool whenever the user shares a YouTube URL or asks anything
    about the content of a YouTube video.

    Args:
        url: YouTube video URL or bare video ID.
        include_timestamps: Whether to prefix each line with [MM:SS] timestamps.
        languages: Preferred language codes in order of preference (default: ['en']).

    Returns:
        The full transcript as a plain-text string, or an error message.
    """
    if languages is None:
        languages = ["en"]
    try:
        video_id = extract_video_id(url)
        entries, _lang_name, lang_code = _fetch_transcript(video_id, languages)
        output = _format_transcript(entries, include_timestamps=include_timestamps)
        return _apply_language_prefix(output, lang_code)
    except TranscriptsDisabled:
        return f"Error: Transcripts are disabled for video '{url}'."
    except NoTranscriptFound:
        return f"Error: No transcript found for video '{url}'."
    except Exception as e:
        return f"Error fetching transcript: {e}"


@mcp.tool()
def get_transcript_as_file(
    url: str,
    include_timestamps: bool = True,
    languages: list[str] | None = None,
    output_path: str = "",
) -> str:
    """
    Fetch the transcript of a YouTube video and save it to a file.

    Use this tool when the user explicitly asks to save or download the
    transcript as a file (e.g. '#get_transcript_as_file').

    The file is saved to the `transcripts/` directory by default, named
    after the video title (e.g. `transcripts/My_Video_Title.txt`).
    Non-English transcripts are suffixed with the language code
    (e.g. `transcripts/My_Video_Title_fr.txt`).

    Args:
        url: YouTube video URL or bare video ID.
        include_timestamps: Whether to prefix each line with [MM:SS] timestamps.
        languages: Preferred language codes in order of preference (default: ['en']).
        output_path: Optional custom file path. If empty, auto-generated from title.

    Returns:
        A message indicating where the file was saved, or an error message.
    """
    if languages is None:
        languages = ["en"]
    try:
        video_id = extract_video_id(url)
        entries, _lang_name, lang_code = _fetch_transcript(video_id, languages)
        content = _apply_language_prefix(
            _format_transcript(entries, include_timestamps=include_timestamps),
            lang_code,
        )

        if output_path:
            save_path = Path(output_path)
        else:
            raw_title = fetch_video_title(video_id)
            safe_title = sanitize_filename(raw_title)
            is_english = lang_code.split("-")[0].lower() == "en"
            transcripts_dir = Path("transcripts")
            if is_english:
                save_path = transcripts_dir / f"{safe_title}.txt"
            else:
                save_path = transcripts_dir / f"{safe_title}_{lang_code}.txt"

        save_path.parent.mkdir(parents=True, exist_ok=True)
        save_path.write_text(content, encoding="utf-8")
        line_count = len(content.splitlines())
        return f"Transcript saved to: {save_path} ({line_count} lines)"

    except TranscriptsDisabled:
        return f"Error: Transcripts are disabled for video '{url}'."
    except NoTranscriptFound:
        return f"Error: No transcript found for video '{url}'."
    except Exception as e:
        return f"Error saving transcript: {e}"


if __name__ == "__main__":
    mcp.run()
