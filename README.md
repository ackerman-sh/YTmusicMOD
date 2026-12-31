# YTmusicMOD

**A personal music player for ad-free listening, with a Python engine and a command-line interface.** The web player is still in development.

## Why I built it

I wanted to search for a track, put together a queue, and let the music play without ad breaks. I also wanted control over what gets saved on my machine and what plays next. So I started with the playback engine and built terminal menus around it.

## From search to playback

| Step | What happens |
| --- | --- |
| Find a track | Search for music and inspect track metadata and available formats. |
| Choose what plays next | Use a playlist, liked songs, or autoplay to refill the queue. |
| Play locally | The web player requests a track by ID. The server checks the playback cache first, then the saved library. |
| Keep a track | A separate download queue tracks saved files and their status in SQLite. |

The player serves cached or saved media without inserting ads. Search and retrieval still contact external services. If a track is missing from both the cache and library, the streaming endpoint returns `404`.

## Try it

After setup, open the playlist menu, create a custom playlist, and add a track you have permission to use. Switch to the search menu to explore other tracks.

## Local setup

Use Python 3.11 or newer with FFmpeg on your PATH. From the root of the repository on Linux, run the following commands.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
mkdir -p bin db
ln -s "$(command -v yt-dlp)" bin/yt-dlp
python -m test_py_files.test_playlists
```

For the search menu use `python -m test_py_files.search_test`. These scripts are interactive clients. Run them from the repository root so that the engine finds its local data folders. For a local preview, run `python -m flask --app run:app run --host 127.0.0.1` and open http://127.0.0.1:5000. This preview skips the background download worker. The separate `python run.py` development launcher starts that worker and enables debug mode on all network interfaces.

The engine creates SQLite databases and cache directories locally. Keep these, downloaded media and local binaries out of version control.
