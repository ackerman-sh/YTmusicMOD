# YTmusicMOD

A Python music library engine with interactive terminal menus for search, playlists, queue management and autoplay. The web interface is a work in progress.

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

For the search menu use `python -m test_py_files.search_test`. These scripts are interactive clients. Run them from the repository root so that the engine finds its local data folders. Use `python run.py` for the experimental Flask interface.

The engine creates SQLite databases and cache directories locally. Keep these, downloaded media and local binaries out of version control.
