from ytmedia import AutoPlayEngine

ap = AutoPlayEngine()

print(ap.get_next("kb_LAfvvCUU"))                     # ✅ raw id
print(ap.get_next("https://youtu.be/kb_LAfvvCUU"))    # ✅ short url
print(ap.get_next("https://www.youtube.com/watch?v=kb_LAfvvCUU"))  # ✅ full url
