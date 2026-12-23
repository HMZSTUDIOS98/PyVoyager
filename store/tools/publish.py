"""Add a reviewed submission to the static catalog. Usage: python tools/publish.py entry.json"""
import json
import sys
from pathlib import Path
from urllib.parse import urlparse

root = Path(__file__).resolve().parents[1]
catalog = root / "catalog.json"
entry = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig"))
for key in ("name", "category", "description", "url"):
    if not isinstance(entry.get(key), str) or not entry[key].strip():
        raise SystemExit(f"Eksik alan: {key}")
if urlparse(entry["url"]).scheme not in ("http", "https"):
    raise SystemExit("Geçerli bir web adresi gerekli.")
entries = json.loads(catalog.read_text(encoding="utf-8-sig")) if catalog.exists() else []
if any(e["name"].casefold() == entry["name"].casefold() for e in entries):
    raise SystemExit("Bu ad katalogda zaten var.")
entries.append({k: entry[k].strip() for k in ("name", "category", "description", "url")})
catalog.write_text(json.dumps(entries, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
(root / "catalog.js").write_text("const publishedEntries = " + json.dumps(entries, ensure_ascii=False) + ";\n", encoding="utf-8")
print("Katalog güncellendi. Değişikliği inceleyip yayımlayın.")
