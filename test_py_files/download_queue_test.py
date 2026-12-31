import time
from ytmedia import DownloadQueueManager

dq = DownloadQueueManager()
dq.start()


def enqueue(video_id: str, intent: str):
    did = dq.enqueue(
        video_id=video_id,
        intent=intent,
        format_id=None,   # auto-resolve inside downloader
    )
    print(f"[+] Enqueued video_id={video_id} as download_id={did}")


def menu():
    print("""
1. Enqueue download
2. Show active downloads
3. Show queue
4. Show all downloads
5. Pause download
6. Resume download
7. Cancel download
8. Delete download
9. Show progress
0. Exit
""")


while True:
    menu()
    ch = input("Choice: ").strip()

    if ch == "1":
        vid = input("Video ID (11 chars): ").strip()
        intent = input("Intent (a/v): ").strip()
        enqueue(vid, intent)

    elif ch == "2":
        for d in dq.get_active_downloads():
            print(
                f"ID={d['id']} | {d['video_id']} | "
                f"{d['progress']:.1f}% | {d['file_status']}"
            )

    elif ch == "3":
        for d in dq.get_queue():
            print(f"ID={d['id']} | {d['video_id']} | queued")

    elif ch == "4":
        for d in dq.get_downloads():
            print(
                f"ID={d['id']} | {d['video_id']} | "
                f"{d['download_status']} | {d['file_status']} | "
                f"{d['progress']:.1f}%"
            )

    elif ch == "5":
        did = int(input("Download ID: "))
        dq.pause(did)
        print("[||] Pause requested")

    elif ch == "6":
        did = int(input("Download ID: "))
        dq.resume(did)
        print("[>] Resume requested")

    elif ch == "7":
        did = int(input("Download ID: "))
        dq.cancel(did)
        print("[X] Cancel requested")

    elif ch == "8":
        did = int(input("Download ID: "))
        dq.delete(did)
        print("[🗑] Delete requested")

    elif ch == "9":
        did = int(input("Download ID: "))
        print(dq.get_progress(did))

    elif ch == "0":
        dq.stop()
        print("Bye 👋")
        break

    time.sleep(0.2)
