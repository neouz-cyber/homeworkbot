import asyncio
from datetime import datetime
from aiogram import Bot
import database as db

async def scheduler_loop(bot: Bot):
    """
    Background scheduler loop that runs once every minute.
    Checks SQLite for:
    1. Simple Mode personal reminders.
    2. Complex Mode teacher reminders.
    3. Complex Mode homework auto-sending.
    """
    # Wait for bot to be ready
    await asyncio.sleep(2)
    print("Scheduler running...")
    
    while True:
        try:
            now = datetime.now()
            current_time_str = now.strftime("%H:%M") # "HH:MM"
            current_date_str = now.strftime("%Y-%m-%d") # "YYYY-MM-DD"
            
            # --- 1. SIMPLE MODE REMINDERS ---
            active_reminders = db.get_all_active_reminders_by_time(current_time_str)
            for rem in active_reminders:
                try:
                    await bot.send_message(
                        chat_id=rem['user_id'],
                        text=f"⏰ **Shaxsiy Eslatma!**\n\n📌 {rem['reminder_text']}"
                    )
                except Exception as e:
                    print(f"Error sending simple reminder to {rem['user_id']}: {e}")

            # --- 2. COMPLEX MODE TEACHER REMINDERS ---
            classes_for_reminder = db.get_all_classes_by_reminder_time(current_time_str)
            for cls in classes_for_reminder:
                # Check if there is scheduled homework for today
                hws = db.get_unsent_homework_for_class_on_date(cls['id'], current_date_str)
                
                if hws:
                    hw_text = hws[0]['homework_text']
                    msg = (
                        f"🔔 **Ustoz, Eslatma!**\n\n"
                        f"Bugun 🏫 **{cls['class_name']}** guruhi uchun uyga vazifa yuboriladi.\n"
                        f"Vazifa soat ⏰ **{cls['homework_send_time']}** da guruhga avtomatik jo'natiladi.\n\n"
                        f"📝 **Vazifa matni:**\n{hw_text}"
                    )
                else:
                    msg = (
                        f"⚠️ **Ustoz, Ogohlantirish!**\n\n"
                        f"Bugun 🏫 **{cls['class_name']}** guruhi uchun uyga vazifa yuborilishi kerak, "
                        f"lekin hali hech qanday vazifa rejalashtirilmagan!\n\n"
                        f"Vazifa berdingizmi? Bot orqali vazifani hoziroq qo'shishingiz mumkin."
                    )
                
                try:
                    await bot.send_message(chat_id=cls['user_id'], text=msg)
                except Exception as e:
                    print(f"Error sending teacher reminder to {cls['user_id']}: {e}")

            # --- 3. COMPLEX MODE HOMEWORK AUTO-SEND ---
            # Get unsent homework scheduled for today's date and the current minute
            hws_to_send = db.get_unsent_homeworks_by_datetime(current_date_str, current_time_str)
            for hw in hws_to_send:
                try:
                    # Determine thread ID for Telegram Topics
                    thread_id = hw.get('telegram_topic_id')
                    
                    # Send homework to linked chat (group/channel) with topic support
                    await bot.send_message(
                        chat_id=hw['telegram_chat_id'],
                        text=f"📚 **BUGUNGI UYGA VAZIFA**\n"
                             f"🏫 Guruh: **{hw['class_name']}**\n\n"
                             f"{hw['homework_text']}",
                        message_thread_id=thread_id
                    )
                    # Mark as sent
                    db.mark_homework_as_sent(hw['id'])
                    
                    # Notify the teacher
                    await bot.send_message(
                        chat_id=hw['user_id'],
                        text=f"✅ **Muvaffaqiyatli yuborildi!**\n\n"
                             f"🏫 **{hw['class_name']}** guruhiga rejalashtirilgan uyga vazifa yuborildi."
                    )
                except Exception as e:
                    print(f"Error sending homework to group {hw['telegram_chat_id']}: {e}")
                    # Inform teacher about the failure
                    try:
                        await bot.send_message(
                            chat_id=hw['user_id'],
                            text=f"❌ **Guruhga yuborishda xatolik yuz berdi!**\n\n"
                                 f"🏫 Guruh: **{hw['class_name']}**\n"
                                 f"Belgilangan Chat ID: `{hw['telegram_chat_id']}`\n\n"
                                 f"**Tafsilot:** {e}\n\n"
                                 f"⚠️ *Iltimos, bot o'sha guruh/kanalga a'zo qilinganini va administrator huquqlari (xabar yuborish) berilganini tekshiring.*"
                        )
                    except Exception as e2:
                        print(f"Error notifying teacher {hw['user_id']}: {e2}")
                        
        except Exception as e:
            print(f"Error in scheduler main loop: {e}")
            
        # Calculate seconds until next minute
        now = datetime.now()
        seconds_left = 60 - now.second
        if seconds_left == 0:
            seconds_left = 60
        await asyncio.sleep(seconds_left)
