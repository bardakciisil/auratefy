"""Telegram botu (polling). Çalıştır: python -m auratefy.bot"""

import asyncio
import logging
import os
import sys

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler, filters

from .denetim import denetle
from .modeller import Rapor
from .sinir import Sinirlayici

log = logging.getLogger(__name__)

_kisi = Sinirlayici(6, 60)
_gunluk = Sinirlayici(int(os.environ.get("AURATEFY_GUNLUK_SINIR", "500")), 86_400)

MODLAR = {"paylasim": "📢 Paylaşım / reklam metni", "gorusme": "📞 Hasta görüşmesi"}
BASLANGIC = (
    "Merhaba, ben Auratefy.\n\n"
    "Sağlık paylaşımlarını ve hasta görüşmelerini kontrol ederim. "
    "Önce neyi kontrol edeceğimizi seçin, sonra metni gönderin."
)
YARDIM = (
    "1. /mod ile metin türünü seçin.\n"
    "2. Metni yapıştırıp gönderin.\n\n"
    "Görüşmelerde satırları “Hasta:” ve “Danışman:” diye başlatırsanız sonuç daha doğru olur.\n\n"
    "Örnek: Saç ekiminde %100 garantili sonuç! Bu haftaya özel 20.000 TL."
)
NOT = "Ön kontroldür; hukuki veya tıbbi görüş yerine geçmez."


def gizlilik() -> str:
    metin = (
        "• Auratefy gönderdiğiniz metni kaydetmez. Mesajınız Telegram sohbetinde kalır.\n"
        "• Telefon, TC no, IBAN ve e-posta incelemeden önce gizlenir. İsimler otomatik gizlenmez.\n"
        "• Lütfen gerçek hastaların adını veya sağlık bilgisini göndermeyin."
    )
    if os.environ.get("AURATEFY_MOTOR") == "claude":
        metin += "\n• Gizlenmiş metin, inceleme için Anthropic'in yurt dışındaki yapay zekâ servisine gönderilir."
    return metin


def rapor_metni(r: Rapor) -> str:
    if not r.kararlar and not r.insan_kontrolu:
        return "\n\n".join(["⚪ Bilinen bir sorun bulunmadı. Bu, metnin kesin olarak uygun olduğu anlamına gelmez.", *r.uyarilar, NOT])
    satirlar = [f"🟡 Puan verilmedi: insan kontrolü gerekli\n{r.neden}" if r.insan_kontrolu
                else f"{'🟢' if r.puan >= 80 else '🟠' if r.puan >= 50 else '🔴'} Puan: {r.puan}/100"]
    for i, k in enumerate(r.kararlar, 1):
        parca = [f"{i}. {'❗' if k.durum == 'kabul' else '❓'} {k.bulgu.sorun}"]
        if k.bulgu.alinti:
            parca.append(f"“{k.bulgu.alinti[:200]}”")
        parca.append(f"Dayanak: {k.kaynak_baslik}" + (" (kalite ölçütü, kanun maddesi değil)" if k.kaynak_turu == "kalite" else ""))
        if k.itiraz:
            parca.append(f"İtiraz: {k.itiraz}")
        parca.append(f"Öneri: {k.bulgu.oneri}")
        satirlar.append("\n".join(parca))
    satirlar += r.uyarilar + [NOT]
    return "\n\n".join(satirlar)


def parcala(metin: str, sinir: int = 4000) -> list[str]:
    parcalar = []
    while len(metin) > sinir:
        kes = metin.rfind("\n", 1, sinir)
        kes = kes if kes > 0 else sinir
        parcalar.append(metin[:kes])
        metin = metin[kes:].lstrip("\n")
    return parcalar + [metin]


def _dugmeler() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[InlineKeyboardButton(ad, callback_data=kod)] for kod, ad in MODLAR.items()])


async def basla(u: Update, _: ContextTypes.DEFAULT_TYPE):
    await u.effective_message.reply_text(f"{BASLANGIC}\n\n{gizlilik()}", reply_markup=_dugmeler())


async def yardim(u: Update, _: ContextTypes.DEFAULT_TYPE):
    await u.effective_message.reply_text(YARDIM)


async def gizlilik_komutu(u: Update, _: ContextTypes.DEFAULT_TYPE):
    await u.effective_message.reply_text(gizlilik())


async def mod_sor(u: Update, _: ContextTypes.DEFAULT_TYPE):
    await u.effective_message.reply_text("Neyi kontrol edelim?", reply_markup=_dugmeler())


async def mod_sec(u: Update, c: ContextTypes.DEFAULT_TYPE):
    await u.callback_query.answer()
    if u.callback_query.data in MODLAR:
        c.user_data["mod"] = u.callback_query.data
        await u.callback_query.edit_message_text(f"Seçildi: {MODLAR[u.callback_query.data]}\n\nŞimdi metni gönderin.")


async def incele(u: Update, c: ContextTypes.DEFAULT_TYPE):
    mesaj = u.effective_message
    if "mod" not in c.user_data:
        await mesaj.reply_text("Önce metnin türünü seçin, sonra metni tekrar gönderin.", reply_markup=_dugmeler())
        return
    if not _kisi.izin(u.effective_user.id):
        await mesaj.reply_text("Çok hızlı gönderdiniz. Bir dakika sonra tekrar deneyin.")
        return
    if not _gunluk.izin("toplam"):
        await mesaj.reply_text("Bugünkü toplam kullanım sınırı doldu. Yarın tekrar deneyin.")
        return
    await mesaj.chat.send_action("typing")
    try:
        rapor = await asyncio.to_thread(denetle, mesaj.text, c.user_data["mod"])
    except ValueError as e:
        await mesaj.reply_text(str(e))
        return
    for parca in parcala(rapor_metni(rapor)):
        await mesaj.reply_text(parca)


async def metin_degil(u: Update, _: ContextTypes.DEFAULT_TYPE):
    await u.effective_message.reply_text("Şimdilik yalnızca yazılı metin inceleyebiliyorum.")


async def hata(u: object, c: ContextTypes.DEFAULT_TYPE):
    # Kullanıcı metni günlüğe yazılmaz; yalnızca hata türü yazılır.
    log.error("Bot hatası: %s", type(c.error).__name__)
    if isinstance(u, Update) and u.effective_message:
        await u.effective_message.reply_text("Bir hata oluştu. Lütfen tekrar deneyin.")


async def menu_kur(app: Application):
    await app.bot.set_my_commands([("start", "Başla"), ("mod", "Metin türünü seç"), ("yardim", "Nasıl kullanılır?"), ("gizlilik", "Verilerim ne oluyor?")])


def uygulama(token: str) -> Application:
    app = Application.builder().token(token).concurrent_updates(8).post_init(menu_kur).build()
    ozel = filters.ChatType.PRIVATE
    app.add_handler(CommandHandler("start", basla, filters=ozel))
    app.add_handler(CommandHandler("yardim", yardim, filters=ozel))
    app.add_handler(CommandHandler("gizlilik", gizlilik_komutu, filters=ozel))
    app.add_handler(CommandHandler("mod", mod_sor, filters=ozel))
    app.add_handler(CallbackQueryHandler(mod_sec))
    app.add_handler(MessageHandler(ozel & filters.UpdateType.MESSAGE & filters.TEXT & ~filters.COMMAND, incele))
    app.add_handler(MessageHandler(ozel & filters.UpdateType.MESSAGE & (filters.VOICE | filters.PHOTO | filters.Document.ALL), metin_degil))
    app.add_error_handler(hata)
    return app


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    # Bu kütüphaneler istek adresini yazar; adreste bot anahtarı bulunur.
    for ad in ("httpx", "httpcore", "httpx2"):
        logging.getLogger(ad).setLevel(logging.WARNING)
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        sys.exit("TELEGRAM_BOT_TOKEN tanımlı değil. @BotFather'dan alıp .env dosyasına yazın.")
    uygulama(token).run_polling(allowed_updates=[Update.MESSAGE, Update.CALLBACK_QUERY])


if __name__ == "__main__":
    main()
