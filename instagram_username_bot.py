#!/usr/bin/env python3
"""
Instagram Kullanıcı Adı Bulucu - Telegram Bot
Railway için: BOT_TOKEN'i environment variable olarak ekle.
"""

import os, time, random, string, logging, requests
from io import BytesIO
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, filters, ContextTypes, ConversationHandler
)

BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN environment variable eksik!")

STATE_MAIN, STATE_LENGTH, STATE_CHARS, STATE_CUSTOM_CHARS, STATE_COUNT = range(5)

logging.basicConfig(format="%(asctime)s - %(levelname)s - %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)

IG_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
    "Connection": "keep-alive",
}

def check_instagram_username(username: str) -> bool:
    try:
        r = requests.get(f"https://www.instagram.com/{username}/",
                         headers=IG_HEADERS, timeout=10, allow_redirects=True)
        return r.status_code == 404
    except Exception:
        return False

def generate_usernames(length, chars, count):
    usernames, attempts = set(), 0
    valid_start = string.ascii_letters + string.digits
    while len(usernames) < count and attempts < count * 100:
        u = "".join(random.choices(chars, k=length))
        if u[0] in valid_start:
            usernames.add(u)
        attempts += 1
    return list(usernames)

def ud(context):
    if "ig" not in context.user_data:
        context.user_data["ig"] = {}
    return context.user_data["ig"]

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    ud(context).clear()
    kb = [[InlineKeyboardButton("🚀 Kullanıcı Adı Bul", callback_data="start_search")]]
    text = ("👋 *Instagram Kullanıcı Adı Bulucu*\n\n"
            "Instagram'da henüz alınmamış kullanıcı adlarını tarar.\n\n"
            "▶️ Başlamak için butona tıkla:")
    if update.message:
        await update.message.reply_text(text, parse_mode="Markdown",
                                        reply_markup=InlineKeyboardMarkup(kb))
    else:
        await update.callback_query.edit_message_text(text, parse_mode="Markdown",
                                                      reply_markup=InlineKeyboardMarkup(kb))
    return STATE_MAIN

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    d = ud(context)

    if data == "start_search":
        kb = [
            [InlineKeyboardButton("5️⃣ 5 hane", callback_data="len_5"),
             InlineKeyboardButton("6️⃣ 6 hane", callback_data="len_6")],
            [InlineKeyboardButton("7️⃣ 7 hane", callback_data="len_7"),
             InlineKeyboardButton("8️⃣ 8 hane", callback_data="len_8")],
            [InlineKeyboardButton("9️⃣ 9 hane", callback_data="len_9"),
             InlineKeyboardButton("🔟 10 hane", callback_data="len_10")],
        ]
        await query.edit_message_text("📏 *Kullanıcı adı kaç karakter olsun?*",
                                      parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(kb))
        return STATE_LENGTH

    if data.startswith("len_"):
        d["length"] = int(data.split("_")[1])
        kb = [
            [InlineKeyboardButton("🔤 Sadece harfler (a-z)", callback_data="chars_alpha")],
            [InlineKeyboardButton("🔢 Sadece rakamlar (0-9)", callback_data="chars_digit")],
            [InlineKeyboardButton("🔡 Harf + Rakam", callback_data="chars_alnum")],
            [InlineKeyboardButton("➕ Harf + Rakam + . _", callback_data="chars_full")],
            [InlineKeyboardButton("✏️ Kendim belirleyeyim", callback_data="chars_custom")],
        ]
        await query.edit_message_text(
            f"✅ Uzunluk: *{d['length']}* karakter\n\n🔣 *Hangi karakterler kullanılsın?*",
            parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(kb))
        return STATE_CHARS

    char_map = {
        "chars_alpha": string.ascii_lowercase,
        "chars_digit": string.digits,
        "chars_alnum": string.ascii_lowercase + string.digits,
        "chars_full":  string.ascii_lowercase + string.digits + "._",
    }
    if data in char_map:
        d["chars"] = char_map[data]
        return await ask_count(query, d)

    if data == "chars_custom":
        await query.edit_message_text(
            "✏️ *Kullanmak istediğin karakterleri yaz.*\n\n"
            "Örnek: `abc123` veya `xyz._`\n"
            "_(Küçük harf, rakam, nokta, alt çizgi kabul edilir)_",
            parse_mode="Markdown")
        return STATE_CUSTOM_CHARS

    if data.startswith("count_"):
        d["count"] = int(data.split("_")[1])
        await query.edit_message_text(
            f"⚙️ *Ayarlar*\n• Uzunluk: `{d['length']}`\n• Karakterler: `{d['chars']}`\n"
            f"• Taranacak: `{d['count']}`\n\n"
            f"🔍 Tarama başlıyor... lütfen bekle.\n_(Yavaş & güvenli mod aktif)_",
            parse_mode="Markdown")
        await do_scan(query, context, d)
        return STATE_MAIN

    if data == "restart":
        return await start(update, context)

async def ask_count(query, d):
    kb = [
        [InlineKeyboardButton("10",  callback_data="count_10"),
         InlineKeyboardButton("25",  callback_data="count_25")],
        [InlineKeyboardButton("50",  callback_data="count_50"),
         InlineKeyboardButton("100", callback_data="count_100")],
    ]
    await query.edit_message_text(
        f"✅ Karakterler: `{d['chars']}`\n\n🔢 *Kaç kullanıcı adı taransın?*",
        parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(kb))
    return STATE_COUNT

async def custom_chars_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    d = ud(context)
    allowed = set(string.ascii_lowercase + string.digits + "._")
    chars = "".join(sorted(set(c for c in update.message.text.strip().lower() if c in allowed)))
    if len(chars) < 2:
        await update.message.reply_text(
            "❌ En az 2 geçerli karakter gir.\nKabul edilenler: a-z, 0-9, nokta, alt çizgi")
        return STATE_CUSTOM_CHARS
    d["chars"] = chars
    kb = [
        [InlineKeyboardButton("10",  callback_data="count_10"),
         InlineKeyboardButton("25",  callback_data="count_25")],
        [InlineKeyboardButton("50",  callback_data="count_50"),
         InlineKeyboardButton("100", callback_data="count_100")],
    ]
    await update.message.reply_text(
        f"✅ Karakterler: `{d['chars']}`\n\n🔢 *Kaç kullanıcı adı taransın?*",
        parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(kb))
    return STATE_COUNT

async def do_scan(query, context, d):
    length, chars, count = d["length"], d["chars"], d["count"]
    candidates = generate_usernames(length, chars, count)
    available = []
    total = len(candidates)
    step = max(1, total // 10)

    for i, username in enumerate(candidates, 1):
        if check_instagram_username(username):
            available.append(username)
        if i % step == 0 or i == total:
            pct = int(i / total * 100)
            bar = "█" * (pct // 10) + "░" * (10 - pct // 10)
            try:
                await query.edit_message_text(
                    f"🔍 Taranıyor... `{bar}` %{pct}\n"
                    f"Kontrol: {i}/{total} | ✅ Müsait: {len(available)}",
                    parse_mode="Markdown")
            except Exception:
                pass
        time.sleep(random.uniform(1.5, 3.0))

    kb = [[InlineKeyboardButton("🔄 Yeni Tarama", callback_data="restart")]]

    if not available:
        await query.edit_message_text(
            f"😔 *{total}* kullanıcı adı tarandı ama müsait bulunamadı.\nFarklı ayarlarla tekrar dene.",
            parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(kb))
        return

    lines = "\n".join(f"• `{u}`" for u in available)
    summary = (f"🎉 *Tarama Tamamlandı!*\n\n"
               f"📊 Taranan: *{total}* | ✅ Müsait: *{len(available)}*\n\n"
               f"*Müsait Kullanıcı Adları:*\n{lines}")
    if len(summary) > 4000:
        summary = summary[:3900] + "\n\n_(+ daha fazlası dosyada)_"

    await query.edit_message_text(summary, parse_mode="Markdown",
                                  reply_markup=InlineKeyboardMarkup(kb))

    now = datetime.now().strftime("%Y%m%d_%H%M%S")
    content = (f"Instagram Müsait Kullanıcı Adları\n"
               f"Tarih: {datetime.now().strftime('%d.%m.%Y %H:%M')}\n"
               f"Uzunluk: {length} | Karakterler: {chars}\n"
               f"Taranan: {total} | Müsait: {len(available)}\n"
               f"{'='*40}\n\n") + "\n".join(available)

    file_bytes = BytesIO(content.encode("utf-8"))
    file_bytes.name = f"musait_{now}.txt"
    await context.bot.send_document(
        chat_id=query.message.chat_id,
        document=file_bytes,
        filename=f"musait_{now}.txt",
        caption=f"📄 {len(available)} müsait kullanıcı adı")

def main():
    app = Application.builder().token(BOT_TOKEN).build()
    conv = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            STATE_MAIN:         [CallbackQueryHandler(button_handler)],
            STATE_LENGTH:       [CallbackQueryHandler(button_handler)],
            STATE_CHARS:        [CallbackQueryHandler(button_handler)],
            STATE_CUSTOM_CHARS: [MessageHandler(filters.TEXT & ~filters.COMMAND, custom_chars_input)],
            STATE_COUNT:        [CallbackQueryHandler(button_handler)],
        },
        fallbacks=[CommandHandler("start", start)],
        per_message=False,
    )
    app.add_handler(conv)
    logger.info("✅ Bot başlatıldı.")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
