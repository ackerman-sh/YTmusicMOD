from ytmedia.format_resolver import resolve_format_id

vid = input("V ID: ")
intent = input("Intent (a/v): ")

fmt, label = resolve_format_id(vid, intent)
print(fmt)
print(label)
