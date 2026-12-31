from ytmedia import (
    AutoPlayEngine,
    PlayQueue,
    QueueModeController,
    QueueMode,
    QueueCoordinator,
    YTPlaylistManager,
    CustomPlaylistManager,
    LikedSongsManager,
)

# =====================================================
# INIT
# =====================================================

queue = PlayQueue()
autoplay = AutoPlayEngine()

yt_mgr = YTPlaylistManager()
custom_mgr = CustomPlaylistManager()
liked_mgr = LikedSongsManager()

mode = QueueModeController(
    queue=queue,
    autoplay_engine=autoplay,
    liked_mgr=liked_mgr,
    yt_playlist_mgr=yt_mgr,
    custom_playlist_mgr=custom_mgr,
)

coordinator = QueueCoordinator(queue, mode)

current_video = None


# =====================================================
# HELPERS (TEST-ONLY)
# =====================================================

def list_yt_playlists():
    rows = yt_mgr.list_playlists()
    if not rows:
        print("No YT playlists found")
        return
    for r in rows:
        print(f"[{r['id']}] {r['name']}")


def list_custom_playlists():
    rows = custom_mgr.list_playlists()
    if not rows:
        print("No custom playlists found")
        return
    for r in rows:
        print(f"[{r['id']}] {r['name']}")


def list_liked_songs():
    rows = liked_mgr.debug_list()
    if not rows:
        print("No liked songs")
        return
    for vid, tier in rows:
        print(f"{vid} (tier {tier})")


# =====================================================
# MENU
# =====================================================

def show_menu():
    print("""
================= MENU =================
--- PLAY ---
1. Play next
2. Set current video (seed autoplay)

--- MODES ---
3. Set AUTOPLAY mode
4. Set YT playlist mode
5. Set CUSTOM playlist mode
6. Set LIKED songs mode

--- YT PLAYLIST ---
7. Add YT playlist
8. Remove YT playlist
9. List YT playlists

--- CUSTOM PLAYLIST ---
10. Create custom playlist
11. Add video to custom playlist
12. List custom playlists

--- LIKED SONGS ---
13. Like song
14. Unlike song
15. Show liked songs

--- QUEUE ---
16. Play-next insert (manual)
17. Show next 5 in queue
18. Clear queue

0. Exit
========================================
""")


# =====================================================
# LOOP
# =====================================================

while True:
    show_menu()
    choice = input("Select: ").strip()

    try:
        # ---------------- PLAY ----------------
        if choice == "1":
            vid = coordinator.next()
            current_video = vid
            print("PLAY:", vid)

        elif choice == "2":
            vid = input("Enter current video ID or URL: ").strip()
            coordinator.set_current_video(vid)
            current_video = vid
            print("Current video set:", vid)

        # ---------------- MODES ----------------
        elif choice == "3":
            coordinator.set_autoplay()
            print("Mode = AUTOPLAY")

        elif choice == "4":
            list_yt_playlists()
            pid = int(input("YT Playlist ID: "))
            coordinator.set_yt_playlist(pid)
            print("Mode = YT PLAYLIST")

        elif choice == "5":
            list_custom_playlists()
            pid = int(input("Custom Playlist ID: "))
            coordinator.set_custom_playlist(pid)
            print("Mode = CUSTOM PLAYLIST")

        elif choice == "6":
            list_liked_songs()
            tiers = input("Tiers (comma separated): ")
            tier_list = [int(t) for t in tiers.split(",")]
            coordinator.set_liked_songs(tier_list)
            print("Mode = LIKED SONGS", tier_list)

        # ---------------- YT PLAYLIST ----------------
        elif choice == "7":
            url = input("Playlist URL or ID: ").strip()
            print(yt_mgr.add_playlist(url))

        elif choice == "8":
            pid = int(input("Playlist ID: "))
            print(yt_mgr.remove_playlist(pid))

        elif choice == "9":
            list_yt_playlists()

        # ---------------- CUSTOM PLAYLIST ----------------
        elif choice == "10":
            name = input("Playlist name: ").strip()
            print(custom_mgr.create_playlist(name))

        elif choice == "11":
            pid = int(input("Playlist ID: "))
            vid = input("Video ID or URL: ").strip()
            print(custom_mgr.add_video(pid, vid))

        elif choice == "12":
            list_custom_playlists()

        # ---------------- LIKED SONGS ----------------
        elif choice == "13":
            vid = input("Video ID: ").strip()
            tier = int(input("Tier (1/2/3): "))
            print(liked_mgr.like(vid, tier))

        elif choice == "14":
            vid = input("Video ID: ").strip()
            print(liked_mgr.unlike(vid))

        elif choice == "15":
            list_liked_songs()

        # ---------------- QUEUE ----------------
        elif choice == "16":
            vid = input("Video ID to play next: ").strip()
            coordinator.play_next(vid)
            print("Inserted at next position")

        elif choice == "17":
            print("QUEUE:", coordinator.peek(5))

        elif choice == "18":
            coordinator.clear_queue()
            print("Queue cleared")

        elif choice == "0":
            break

        else:
            print("Invalid option")

    except Exception as e:
        print("ERROR:", e)
