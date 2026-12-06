# KassaNazorat Baholash Papkasi (`eval/`)

## Ground Truth YAML Strukturasi
```yaml
store_id: store-pilot-01
register_id: kassa-1
video_path: /path/to/local_consented_clip.mp4   # Faqat lokal baholash uchun, diskda saqlanmaydi
duration_sec: 3600
consent_verified: true
annotator_id: annotator-1
events:
  - ts_start: 124.5
    ts_end: 127.0
    type: bypass_scan
    register_id: kassa-1
    reason_tag: yoruglik   # yoruglik | tosilish | burchak | tirbandlik | boshqa
    note: "Kechki soya tufayli skaner chizig'i xira"
```

## Qoidalar
1. **Do'konlar kesishmasin:** `eval/split.py` har doim `store_id` bo'yicha ajratadi.
2. **Namuna yetarli bo'lmasa:** `min_samples=5` dan kam bo'lsa metrika `"yetarli emas"` deb chiqadi.
3. **Yorliqlash vositasi:** `python3 -m eval.annotator --port 8095`
