import logging
import os
import re
import time
from collections import defaultdict
from typing import Optional

from telegram import Update, ChatMember
from telegram.constants import ChatType
from telegram.ext import (
    Application,
    ContextTypes,
    MessageHandler,
    filters,
)

# =========================
# ENV / SETTINGS
# =========================

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()

# son neçə saniyə içində neçə nəfər əlavə etsə ban olsun
INVITE_TIME_WINDOW = int(os.getenv("INVITE_TIME_WINDOW", "15"))
INVITE_LIMIT = int(os.getenv("INVITE_LIMIT", "3"))

# adminlərə toxunma
IGNORE_ADMINS = os.getenv("IGNORE_ADMINS", "true").lower() == "true"

# mətn pozuntusunda mesajı sil + ban
BAN_ON_BAD_TEXT = os.getenv("BAN_ON_BAD_TEXT", "true").lower() == "true"

# media gələndə sil + ban
BAN_ON_MEDIA = os.getenv("BAN_ON_MEDIA", "true").lower() == "true"

# hansı media növlərini bloklamaq istəyirsən
BLOCK_PHOTO = os.getenv("BLOCK_PHOTO", "true").lower() == "true"
BLOCK_VIDEO = os.getenv("BLOCK_VIDEO", "true").lower() == "true"
BLOCK_STICKER = os.getenv("BLOCK_STICKER", "true").lower() == "true"
BLOCK_ANIMATION = os.getenv("BLOCK_ANIMATION", "true").lower() == "true"
BLOCK_DOCUMENT = os.getenv("BLOCK_DOCUMENT", "true").lower() == "true"
BLOCK_VOICE = os.getenv("BLOCK_VOICE", "false").lower() == "true"
BLOCK_VIDEO_NOTE = os.getenv("BLOCK_VIDEO_NOTE", "false").lower() == "true"

# qadağan sözlər
DEFAULT_BANNED_WORDS = {
    "porno", "seks", "sex", "18+", "nude", "onlyfans",
    "fuck", "bitch", "amk", "aq", "orospu",
    "sik", "sikim", "yarraq", "göt", "gijdillaq",
    "pizda", "fahişe", "escort"
}

# reklam/link/mention
DEFAULT_BAD_PATTERNS = [
    "http://",
    "https://",
    "t.me/",
    "telegram.me/",
    "@"
]

# əlavə qadağan sözləri ENV ilə verə bilərsən:
# EXTRA_BANNED_WORDS=word1,word2,word3
extra_words_raw = os.getenv("EXTRA_BANNED_WORDS", "").strip()
if extra_words_raw:
    for item in extra_words_raw.split(","):
        w = item.strip().lower()
        if w:
            DEFAULT_BANNED_WORDS.add(w)

# mention regex: sadəcə @ yazıldığı üçün hər şeyi banlamasın deyə username pattern yoxlanır
MENTION_REGEX = re.compile(r"(^|\s)@[A-Za-z0-9_]{4,}")

# invite izləmə
invite_tracker = defaultdict(list)

# =========================
# LOGGING
# =========================

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO
)
logger = logging.getLogger("dark_security_bot")


# =========================
# HELPERS
# =========================

async def is_user_admin(chat_id: int, user_id: int, context: ContextTypes.DEFAULT_TYPE) -> bool:
    try:
        member = await context.bot.get_chat_member(chat_id, user_id)
        return member.status in [ChatMember.ADMINISTRATOR, ChatMember.OWNER]
    except Exception as e:
        logger.error("Admin check xətası: %s", e)
        return False


def contains_banned_word(text: str) -> Optional[str]:
    lowered = text.lower()
    for word in DEFAULT_BANNED_WORDS:
        if word in lowered:
            return word
    return None


def contains_bad_pattern(text: str) -> Optional[str]:
    lowered = text.lower()
    for pattern in DEFAULT_BAD_PATTERNS:
        if pattern in lowered:
            return pattern

    if MENTION_REGEX.search(text):
        return "@mention"

    return None


async def delete_message_safe(message) -> None:
    try:
        await message.delete()
    except Exception as e:
        logger.warning("Mesaj silinmədi: %s", e)


async def ban_user_safe(chat_id: int, user_id: int, context: ContextTypes.DEFAULT_TYPE) -> None:
    try:
        await context.bot.ban_chat_member(chat_id=chat_id, user_id=user_id)
    except Exception as e:
        logger.error("Ban xətası: %s", e)


async def send_notice_safe(chat_id: int, text: str, context: ContextTypes.DEFAULT_TYPE) -> None:
    try:
        await context.bot.send_message(chat_id=chat_id, text=text)
    except Exception as e:
        logger.warning("Bildiriş göndərilmədi: %s", e)


async def punish_user(update: Update, context: ContextTypes.DEFAULT_TYPE, reason: str) -> None:
    message = update.effective_message
    user = update.effective_user
    chat = update.effective_chat

    if not message or not user or not chat:
        return

    if IGNORE_ADMINS and await is_user_admin(chat.id, user.id, context):
        return

    await delete_message_safe(message)
    await ban_user_safe(chat.id, user.id, context)
    logger.info("User %s banlandı | səbəb: %s", user.id, reason)

    await send_notice_safe(
        chat.id,
        f"🚫 İstifadəçi qayda pozduğu üçün qrupdan uzaqlaşdırıldı.\nSəbəb: {reason}",
        context
    )


def media_reason(message) -> Optional[str]:
    if message.photo and BLOCK_PHOTO:
        return "Şəkil göndərildi"
    if message.video and BLOCK_VIDEO:
        return "Video göndərildi"
    if message.sticker and BLOCK_STICKER:
        return "Sticker göndərildi"
    if message.animation and BLOCK_ANIMATION:
        return "GIF/animation göndərildi"
    if message.document and BLOCK_DOCUMENT:
        return "Fayl/document göndərildi"
    if message.voice and BLOCK_VOICE:
        return "Səs mesajı göndərildi"
    if message.video_note and BLOCK_VIDEO_NOTE:
        return "Video note göndərildi"
    return None


# =========================
# HANDLERS
# =========================

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    user = update.effective_user
    chat = update.effective_chat

    if not message or not user or not chat or not message.text:
        return

    if chat.type not in [ChatType.GROUP, ChatType.SUPERGROUP]:
        return

    if IGNORE_ADMINS and await is_user_admin(chat.id, user.id, context):
        return

    text = message.text.strip()

    bad_word = contains_banned_word(text)
    if bad_word:
        if BAN_ON_BAD_TEXT:
            await punish_user(update, context, f"Qadağan söz aşkarlandı: {bad_word}")
        else:
            await delete_message_safe(message)
        return

    bad_pattern = contains_bad_pattern(text)
    if bad_pattern:
        if BAN_ON_BAD_TEXT:
            await punish_user(update, context, f"Qadağan link/mention aşkarlandı: {bad_pattern}")
        else:
            await delete_message_safe(message)
        return


async def handle_caption(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    user = update.effective_user
    chat = update.effective_chat

    if not message or not user or not chat:
        return

    if chat.type not in [ChatType.GROUP, ChatType.SUPERGROUP]:
        return

    if IGNORE_ADMINS and await is_user_admin(chat.id, user.id, context):
        return

    caption = message.caption or ""
    if not caption:
        return

    bad_word = contains_banned_word(caption)
    if bad_word:
        if BAN_ON_BAD_TEXT:
            await punish_user(update, context, f"Caption içində qadağan söz: {bad_word}")
        else:
            await delete_message_safe(message)
        return

    bad_pattern = contains_bad_pattern(caption)
    if bad_pattern:
        if BAN_ON_BAD_TEXT:
            await punish_user(update, context, f"Caption içində qadağan link/mention: {bad_pattern}")
        else:
            await delete_message_safe(message)
        return


async def handle_media(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    user = update.effective_user
    chat = update.effective_chat

    if not message or not user or not chat:
        return

    if chat.type not in [ChatType.GROUP, ChatType.SUPERGROUP]:
        return

    if IGNORE_ADMINS and await is_user_admin(chat.id, user.id, context):
        return

    reason = media_reason(message)
    if reason and BAN_ON_MEDIA:
        await punish_user(update, context, reason)
    elif reason:
        await delete_message_safe(message)


async def handle_new_members(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    inviter = update.effective_user
    chat = update.effective_chat

    if not message or not inviter or not chat:
        return

    if chat.type not in [ChatType.GROUP, ChatType.SUPERGROUP]:
        return

    if IGNORE_ADMINS and await is_user_admin(chat.id, inviter.id, context):
        return

    added_members = message.new_chat_members
    if not added_members:
        return

    now = time.time()

    for _ in added_members:
        invite_tracker[inviter.id].append(now)

    invite_tracker[inviter.id] = [
        t for t in invite_tracker[inviter.id]
        if now - t <= INVITE_TIME_WINDOW
    ]

    added_count = len(invite_tracker[inviter.id])
    logger.info("User %s son %s saniyədə %s nəfər əlavə edib", inviter.id, INVITE_TIME_WINDOW, added_count)

    if added_count >= INVITE_LIMIT:
        await delete_message_safe(message)
        await ban_user_safe(chat.id, inviter.id, context)
        logger.info("User %s çoxlu üzv əlavə etdiyinə görə banlandı", inviter.id)

        await send_notice_safe(
            chat.id,
            f"🚫 İstifadəçi çox qısa müddətdə çox adam əlavə etdiyi üçün banlandı.\n"
            f"Limit: {INVITE_LIMIT} nəfər / {INVITE_TIME_WINDOW} saniyə",
            context
        )


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.error("Xəta baş verdi: %s", context.error)


# =========================
# MAIN
# =========================

def main() -> None:
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN tapılmadı. Railway/Render Variables bölməsinə əlavə et.")

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    app.add_handler(
        MessageHandler(
            (filters.PHOTO | filters.VIDEO | filters.Document.ALL | filters.Sticker.ALL | filters.ANIMATION)
            & filters.Caption(True),
            handle_caption
        )
    )

    app.add_handler(
        MessageHandler(
            filters.PHOTO
            | filters.VIDEO
            | filters.Sticker.ALL
            | filters.ANIMATION
            | filters.Document.ALL
            | filters.VOICE
            | filters.VIDEO_NOTE,
            handle_media
        )
    )

    app.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, handle_new_members))

    app.add_error_handler(error_handler)

    logger.info("Bot işə düşdü...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
