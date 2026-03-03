# mcp-youtube-transcript

> **GitHub slug:** `mcp-youtube-transcript`  
> **Description:** An MCP server that fetches YouTube video transcripts on demand — no API key required.

An [MCP (Model Context Protocol)](https://modelcontextprotocol.io/) server that lets AI assistants (GitHub Copilot, Claude Desktop, etc.) fetch YouTube transcripts directly as a tool call. No YouTube API key required.

---

## Features

- `get_transcript` — fetch a transcript and return it as a string (default)
- `get_transcript_as_file` — fetch and save the transcript to a file (triggered by `#get_transcript_as_file`)
- English-first language selection (manual captions preferred over auto-generated)
- Falls back to any available language if English is not present
- Optional `[MM:SS]` timestamps
- Auto-named output files based on the video title (`transcripts/Video_Title.txt`)
- Non-English transcripts suffixed with language code (`transcripts/Video_Title_fr.txt`)
- No YouTube API key required

---

## Requirements

- Python 3.10+
- [`youtube-transcript-api`](https://github.com/jdepoix/youtube-transcript-api)
- [`requests`](https://pypi.org/project/requests/)
- [`mcp[cli]`](https://pypi.org/project/mcp/)

---

## Installation

```bash
git clone https://github.com/YOUR_USERNAME/mcp-youtube-transcript.git
cd mcp-youtube-transcript
bash install_requirements.sh
```

Or manually:

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

---

## VS Code / GitHub Copilot setup

The repository ships with a `.vscode/mcp.json` that registers the server automatically when you open the folder in VS Code with the GitHub Copilot extension.

```json
{
  "servers": {
    "mcp-youtube-transcript": {
      "type": "stdio",
      "command": "${workspaceFolder}/venv/bin/python",
      "args": ["${workspaceFolder}/server.py"]
    }
  }
}
```

Once the server is running, GitHub Copilot will automatically call `get_transcript` when you share a YouTube URL in chat.

---

## Claude Desktop setup

Add to `~/Library/Application Support/Claude/claude_desktop_config.json` (macOS) or the equivalent on your OS:

```json
{
  "mcpServers": {
    "mcp-youtube-transcript": {
      "command": "/path/to/venv/bin/python",
      "args": ["/path/to/mcp-youtube-transcript/server.py"]
    }
  }
}
```

---

## Usage

Once the MCP server is connected to your AI assistant:

**Summarize a video:**
```
#get_transcript https://www.youtube.com/watch?v=dQw4w9WgXcQ and Summarize 
```

**Save the transcript to a file:**
```
#get_transcript_as_file https://www.youtube.com/watch?v=dQw4w9WgXcQ
```

**Prefer a specific language:**
The `languages` parameter accepts a list of BCP-47 language codes, e.g. `["fr", "es", "en"]`.

---

## Available tools

| Tool | Description |
|------|-------------|
| `get_transcript` | Returns the transcript as a string. Supports `include_timestamps` and `languages` parameters. |
| `get_transcript_as_file` | Saves the transcript to disk. Supports all `get_transcript` parameters plus an optional `output_path`. |

---


## License

MIT
