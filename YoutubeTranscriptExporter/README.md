# Nexa Transcript Harvester

Bir YouTube kanalının **tüm** video transkriptlerini otomatik olarak hasat edip yapılandırılmış bir arşive dönüştürür.

## Kurulum

### Windows

Sistem genelindeki Python (özellikle Microsoft Store / admin ile kurulmuş)
`C:\Python312\share` gibi klasörlere yazma izni vermeyebilir
(`WinError 5: Erişim engellendi`). Çözüm: **sanal ortam (venv)** kullanın —
`--user` de işe yarar ama venv daha temizdir:

```powershell
cd C:\Users\ygt\Desktop\NexaTranscriptHarvester
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

`ffmpeg` Windows'ta `sudo apt` ile kurulmaz. Üç seçenek:

```powershell
# 1) winget (Windows 10/11'de hazır gelir)
winget install ffmpeg

# 2) choco (Chocolatey kuruluysa)
choco install ffmpeg

# 3) Manuel: https://www.gyan.dev/ffmpeg/builds/ adresinden "release full" zip'i
#    indirip klasörü PATH'e ekleyin, ardından yeni bir terminal açın.
```

Kurulumdan sonra doğrulayın:
```powershell
ffmpeg -version
```

### macOS / Linux

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# ffmpeg
brew install ffmpeg          # macOS
sudo apt install ffmpeg      # Ubuntu/Debian
```

> `faster-whisper` ilk çalıştırmada modeli indirir (varsayılan: `small`, ~500 MB).
> Sadece resmi/otomatik altyazısı olan videolarla çalışacaksanız `.env` içinde
> `USE_WHISPER_FALLBACK=false` yaparak bu bağımlılığı hiç tetiklemeyebilirsiniz —
> bu durumda `ffmpeg` de gerekmez.

## Kullanım

```bash
python main.py
# veya doğrudan argümanla
python main.py --channel "@YigitNarin"
```

Kabul edilen girdi formatları:
- `@kullaniciadi`
- Kanal adı (düz metin)
- Kanal URL'si (`https://youtube.com/@kanal`)
- Playlist URL'si (`https://youtube.com/playlist?list=...`)

## Çıktı Yapısı

```
output/
  <Kanal Adı>/
    001/video.txt
    002/video.txt
    ...
    master.txt
    videos.csv
    metadata.json
  logs.txt
```

## Konfigürasyon (`.env`)

`.env.example` dosyasını `.env` olarak kopyalayıp düzenleyin:

| Değişken | Varsayılan | Açıklama |
|---|---|---|
| `MAX_WORKERS` | 10 | Paralel iş parçacığı sayısı |
| `PREFERRED_LANGUAGES` | tr,en | Tercih edilen altyazı dilleri (öncelik sırasıyla) |
| `ALLOW_AUTO_GENERATED` | true | YouTube'un otomatik altyazısına izin ver |
| `USE_WHISPER_FALLBACK` | true | Altyazı yoksa Whisper ile üret |
| `WHISPER_MODEL` | small | tiny / base / small / medium / large-v3 |
| `WHISPER_DEVICE` | cpu | cpu / cuda |
| `RESUME_SUPPORT` | true | Daha önce işlenmiş videoları atla (kaldığı yerden devam) |

## Hata Yönetimi

- Altyazı kapalıysa → otomatik Whisper fallback
- Video silinmiş/erişilemezse → atlanır, `logs.txt`'e yazılır
- Yaş kısıtlı / bölge kısıtlı videolar → loglanır, `videos.csv`'de "Hayır" olarak işaretlenir
- Ağ hataları → `MAX_RETRIES` kadar üstel geri çekilmeyle yeniden denenir
- Yarıda kesilen çalıştırmalar → `RESUME_SUPPORT=true` iken kaldığı yerden devam eder

## Genişletme Noktaları (v2 için hazır iskelet)

Mevcut modüler yapı şu eklemeler için doğrudan uygundur:
- `writer.py`'ye PDF/DOCX/Markdown exporter eklemek
- `master.txt` çıktısını ChromaDB/FAISS'e besleyen ayrı bir `indexer.py`
- LLM ile otomatik özetleme/etiketleme için `summarizer.py`
- Zaman damgalı transkript: `transcript.py`'de `_flatten()` yerine ham segment listesini koruyan alternatif yazıcı
