import asyncio
import sys
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

import config
import database as db
from handlers import router as main_router
from scheduler import scheduler_loop

async def main():
    # 1. Check token validity
    if not config.is_token_valid():
        print("=" * 60)
        print("❌ XATOLIK: Telegram Bot Token topilmadi yoki o'rnatilmadi!")
        print("Iltimos, loyiha papkasidagi '.env' faylini ochib,")
        print("BOT_TOKEN=YOUR_TELEGRAM_BOT_TOKEN_HERE satrini o'z bot tokeningiz bilan almashtiring.")
        print("Tokenni @BotFather orqali olishingiz mumkin.")
        print("=" * 60)
        sys.exit(1)

    # 1b. Check OWNER_ID validity
    if not config.is_owner_id_valid():
        print("=" * 60)
        print("❌ XATOLIK: OWNER_ID o'rnatilmagan!")
        print("Iltimos, '.env' faylini ochib,")
        print("OWNER_ID=YOUR_TELEGRAM_USER_ID_HERE satrini o'z Telegram ID raqamingiz bilan almashtiring.")
        print("ID raqamingizni bilish uchun @userinfobot ga /start yuboring.")
        print("=" * 60)
        sys.exit(1)

    print("🤖 Bot ishga tushmoqda...")

    # 2. Initialize SQLite Database
    try:
        db.init_db()
        print("📁 SQLite ma'lumotlar bazasi muvaffaqiyatli yuklandi.")
    except Exception as e:
        print(f"❌ Ma'lumotlar bazasini yuklashda xatolik: {e}")
        sys.exit(1)

    # 3. Create Bot and Dispatcher instance
    # We use DefaultBotProperties for standard Markdown formatting
    bot = Bot(
        token=config.BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.MARKDOWN)
    )
    dp = Dispatcher()

    # 4. Include Routers
    dp.include_router(main_router)

    # 5. Start Background Scheduler Task
    # asyncio.create_task schedules it in the background of our asyncio loop
    scheduler_task = asyncio.create_task(scheduler_loop(bot))
    print("⏰ Fon Scheduleri ishga tushirildi (har daqiqada tekshiradi).")

    # 6. Start Long Polling
    print("🚀 Bot muvaffaqiyatli ishlamoqda! Telegram'da /start yuboring.")
    try:
        # Delete webhook to ensure polling works cleanly
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)
    except Exception as e:
        print(f"❌ Bot ishlashida xatolik yuz berdi: {e}")
    finally:
        # Cancel scheduler when bot stops
        scheduler_task.cancel()
        await bot.session.close()
        print("🛑 Bot to'xtatildi.")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        print("👋 Bot faoliyati yakunlandi.")
