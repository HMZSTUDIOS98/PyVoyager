# PyVoyager Store

GitHub Pages üzerinde çalışan statik mağaza.

## İkonlar

`python tools/generate_icons.py` SVG ikonlarını yeniden üretir.

## Eklenti başvuruları

Ziyaretçiler Eklenti yayımla sayfasından GitHub issue başvurusu hazırlayabilir.
Yönetici başvuruyu inceler ve JSON bölümünü bir dosyaya kaydeder.

`python tools/publish.py entry.json`

Komut katalog dosyalarını günceller. Yönetici değişiklikleri inceleyip main dalına
gönderdiğinde GitHub Pages yeni kataloğu yayımlar. Başvurular otomatik onaylanmaz.
