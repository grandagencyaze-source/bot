# Dark Security Bot

Telegram qrup nəzarət botu.

## Funksiyalar
- Qısa vaxtda çox adam əlavə edən istifadəçini banlayır
- Söyüş / 18+ söz / reklam linki / @mention aşkarlananda mesajı silib banlayır
- Şəkil, video, sticker, gif, document kimi medianı bloklayır
- Adminlərə toxunmur

## Railway quraşdırma
1. Bu faylları GitHub repo-ya yüklə
2. Railway-də `New Project` -> `Deploy from GitHub repo`
3. Variables bölməsində aşağıdakı dəyərləri əlavə et

### Mütləq variable
- `BOT_TOKEN` = BotFather-dan aldığın token

### İstəyə bağlı variable-lar
- `INVITE_TIME_WINDOW` = `15`
- `INVITE_LIMIT` = `3`
- `IGNORE_ADMINS` = `true`
- `BAN_ON_BAD_TEXT` = `true`
- `BAN_ON_MEDIA` = `true`
- `BLOCK_PHOTO` = `true`
- `BLOCK_VIDEO` = `true`
- `BLOCK_STICKER` = `true`
- `BLOCK_ANIMATION` = `true`
- `BLOCK_DOCUMENT` = `true`
- `BLOCK_VOICE` = `false`
- `BLOCK_VIDEO_NOTE` = `false`
- `EXTRA_BANNED_WORDS` = `soz1,soz2,soz3`

## Botu qrupa əlavə et
Botu qrupuna əlavə et və admin ver:
- Delete messages
- Ban users

## Lokal test
```bash
pip install -r requirements.txt
export BOT_TOKEN="SENIN_TOKEN"
python bot.py
```
