# test_meta.py

import json
import time

from ytmedia import (
    get_metadata,
    get_metadata_batch,
    start_metadata_fetch,
    start_metadata_fetch_batch,
    is_metadata_ready,
    wait_metadata,
    delete_old_half_metadata,
    clear_metadata,
    get_meta_storage_size,     # NEW
    get_all_saved_metadata,    # NEW
)


# --------------------------------------------------
# Helpers
# --------------------------------------------------

def pretty(obj):
    print(json.dumps(obj, indent=2, ensure_ascii=False))


def menu():
    print("""
=======================
 YTMEDIA META TEST
=======================
1. Fetch metadata (SYNC - single)
2. Fetch metadata (SYNC - batch)
3. Fetch metadata (ASYNC - single)
4. Fetch metadata (ASYNC - batch)
5. Delete OLD HALF metadata
6. Clear ALL metadata
7. Show metadata DB size
8. Show ALL saved metadata
0. Exit
""")


# --------------------------------------------------
# Main loop
# --------------------------------------------------

while True:
    menu()
    choice = input("Select option: ").strip()

    # ----------------------------------------------
    # SYNC SINGLE
    # ----------------------------------------------
    if choice == "1":
        value = input("Enter video ID or URL: ").strip()
        meta = get_metadata(value)

        if not meta:
            print("❌ No metadata fetched")
        else:
            print("\n=== METADATA (SYNC SINGLE) ===")
            pretty(meta)

    # ----------------------------------------------
    # SYNC BATCH
    # ----------------------------------------------
    elif choice == "2":
        print("Enter video IDs or URLs (comma separated):")
        values = input("> ").split(",")

        metas = get_metadata_batch([v.strip() for v in values])

        print(f"\n=== METADATA (SYNC BATCH) [{len(metas)} items] ===")
        for vid, meta in metas.items():
            print(f"\n--- {vid} ---")
            pretty(meta)

    # ----------------------------------------------
    # ASYNC SINGLE
    # ----------------------------------------------
    elif choice == "3":
        value = input("Enter video ID or URL: ").strip()
        job_id = start_metadata_fetch(value)

        print(f"[+] Job started: {job_id}")
        print("Waiting...")

        while not is_metadata_ready(job_id):
            time.sleep(0.3)

        meta = wait_metadata(job_id)

        print("\n=== METADATA (ASYNC SINGLE) ===")
        pretty(meta)

    # ----------------------------------------------
    # ASYNC BATCH
    # ----------------------------------------------
    elif choice == "4":
        print("Enter video IDs or URLs (comma separated):")
        values = [v.strip() for v in input("> ").split(",")]

        job_ids = start_metadata_fetch_batch(values)
        print(f"[+] Started {len(job_ids)} jobs")

        pending = set(job_ids)
        results = []

        while pending:
            for job_id in list(pending):
                if is_metadata_ready(job_id):
                    meta = wait_metadata(job_id)
                    if meta:
                        results.append(meta)
                    pending.remove(job_id)
            time.sleep(0.3)

        print(f"\n=== METADATA (ASYNC BATCH) [{len(results)} items] ===")
        for meta in results:
            print(f"\n--- {meta['video_id']} ---")
            pretty(meta)

    # ----------------------------------------------
    # DELETE OLD HALF
    # ----------------------------------------------
    elif choice == "5":
        deleted = delete_old_half_metadata()
        print(f"[+] Deleted {deleted} old metadata rows")

    # ----------------------------------------------
    # CLEAR ALL
    # ----------------------------------------------
    elif choice == "6":
        confirm = input("Are you sure? (yes/no): ").lower()
        if confirm == "yes":
            clear_metadata()
            print("[+] All metadata cleared")
        else:
            print("[-] Cancelled")

    # ----------------------------------------------
    # SHOW DB SIZE
    # ----------------------------------------------
    elif choice == "7":
        size = get_meta_storage_size()
        print("\n=== META STORAGE SIZE ===")
        print(f"Raw bytes : {size['bytes']}")
        print(f"Readable  : {size['human']}")

    # ----------------------------------------------
    # SHOW ALL SAVED METADATA
    # ----------------------------------------------
    elif choice == "8":
        metas = get_all_saved_metadata()
        print(f"\n=== ALL SAVED METADATA [{len(metas)} items] ===")

        for meta in metas:
            print(f"\n--- {meta['video_id']} ---")
            pretty(meta)

    # ----------------------------------------------
    # EXIT
    # ----------------------------------------------
    elif choice == "0":
        print("Bye 👋")
        break

    else:
        print("Invalid option ❌")
