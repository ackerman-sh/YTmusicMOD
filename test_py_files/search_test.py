# search_test.py

from ytmedia import (
    YouTubeSearchFeed,
    get_all_search_queries,
    delete_search_query,
    clear_search_history,
)
import time


def print_history():
    print("\n--- Search History ---")
    history = get_all_search_queries()
    if not history:
        print("(empty)")
        return
    for h in history:
        print(f"ID={h['id']} | {h['query']} | {h['last_searched_at']}")


def menu():
    print("""
1. New search
2. Fetch next results
3. Show search history
4. Delete a search entry
5. Clear search history
0. Exit
""")


feed = None

while True:
    menu()
    choice = input("Choice: ").strip()

    if choice == "1":
        q = input("Search query: ").strip()
        feed = YouTubeSearchFeed(q)
        print(f"[+] Search started for: '{q}'")
    

    elif choice == "2":
        if not feed:
            print("[-] Start a search first")
            continue

        results = feed.fetch_next()
        if not results:
            print("[!] No more results")
            continue

        print("\n--- Results ---")
        for r in results:
            kind = "PLAYLIST" if r["is_playlist"] else "VIDEO"
            print(f"{kind} | {r['video_id']} | {r['url']}")

    elif choice == "3":
        print_history()

    elif choice == "4":
        sid = int(input("Search ID to delete: "))
        delete_search_query(sid)
        print("[✓] Deleted")

    elif choice == "5":
        clear_search_history()
        print("[✓] History cleared")

    elif choice == "0":
        print("Bye 👋")
        break

    else:
        print("Invalid choice")

    time.sleep(0.2)
