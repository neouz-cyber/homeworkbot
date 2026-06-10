import re
from datetime import datetime, timedelta
from typing import Optional
from aiogram import Router, F, Bot
from aiogram.filters import Command, CommandObject
from aiogram.types import Message, CallbackQuery, ReplyKeyboardRemove
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

import database as db
import keyboards as kb

router = Router()

# --- HELPER: get the right main menu for a user ---
def _get_main_menu(user_id: int):
    """Returns the appropriate main menu reply keyboard for the user."""
    mode = db.get_user_mode(user_id)
    owner = db.is_owner(user_id)
    if mode == "simple":
        return kb.get_simple_main_menu(is_owner=owner)
    else:
        return kb.get_complex_main_menu(is_owner=owner)

# --- FSM STATES ---

class SimpleReminderStates(StatesGroup):
    waiting_for_text = State()
    waiting_for_time = State()

class ClassStates(StatesGroup):
    waiting_for_name = State()
    waiting_for_chat_id = State()
    waiting_for_topic_id = State()

class ClassEditStates(StatesGroup):
    waiting_for_new_name = State()
    waiting_for_new_chat_id = State()
    waiting_for_new_topic_id = State()
    waiting_for_new_send_time = State()
    waiting_for_new_reminder_time = State()

class HomeworkStates(StatesGroup):
    waiting_for_date = State()
    waiting_for_time = State()
    waiting_for_text = State()

class AddTeacherStates(StatesGroup):
    waiting_for_user_id = State()
    waiting_for_name = State()

# --- REGULAR EXPRESSIONS & VALIDATORS ---
TIME_PATTERN = re.compile(r"^([0-1]?[0-9]|2[0-3]):[0-5][0-9]$")
DATE_PATTERN = re.compile(r"^\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])$")

def validate_time(time_str: str) -> bool:
    """Validates HH:MM format."""
    return bool(TIME_PATTERN.match(time_str.strip()))

def format_time(time_str: str) -> str:
    """Standardizes time string to HH:MM format."""
    parts = time_str.strip().split(':')
    return f"{int(parts[0]):02d}:{int(parts[1]):02d}"

def validate_date(date_str: str) -> bool:
    """Validates YYYY-MM-DD format."""
    val = date_str.strip().lower()
    if val in ["bugun", "ertaga"]:
        return True
    return bool(DATE_PATTERN.match(val))

def parse_date(date_str: str) -> str:
    """Parses date string to standard YYYY-MM-DD format."""
    val = date_str.strip().lower()
    now = datetime.now()
    if val == "bugun":
        return now.strftime("%Y-%m-%d")
    elif val == "ertaga":
        return (now + timedelta(days=1)).strftime("%Y-%m-%d")
    return val

# --- AUTHORIZATION CHECK ---
async def check_auth(message_or_callback) -> bool:
    """Checks if the user is authorized (owner or registered teacher).
    Returns True if authorized, False otherwise (and sends rejection message).
    """
    if isinstance(message_or_callback, CallbackQuery):
        user_id = message_or_callback.from_user.id
    else:
        user_id = message_or_callback.from_user.id
    
    if db.is_authorized(user_id):
        return True
    
    reject_msg = (
        "🚫 **Ruxsat yo'q!**\n\n"
        "Siz ushbu botdan foydalanishga ruxsat berilmagan.\n"
        "Iltimos, bot egasiga murojaat qiling."
    )
    if isinstance(message_or_callback, CallbackQuery):
        await message_or_callback.answer("Ruxsat yo'q!", show_alert=True)
    else:
        await message_or_callback.answer(reject_msg)
    return False

# --- GLOBAL CANCEL CALLBACK ---
@router.callback_query(F.data == "cancel_action")
async def cancel_action_callback(callback: CallbackQuery, state: FSMContext):
    """Cancels any active FSM state and goes back."""
    if not await check_auth(callback):
        return
    await state.clear()
    user_id = callback.from_user.id
    
    await callback.answer("Amal bekor qilindi.")
    await callback.message.answer(
        "🏠 Bosh menyu. Kerakli bo'limni tanlang:",
        reply_markup=_get_main_menu(user_id)
    )

# --- START COMMAND ---
@router.message(Command("start"))
async def start_command(message: Message, state: FSMContext):
    """Greets the user and triggers mode selection."""
    await state.clear()
    user_id = message.from_user.id
    
    # Owner always has access
    if not db.is_authorized(user_id):
        await message.answer(
            "🚫 **Ruxsat yo'q!**\n\n"
            "Siz ushbu botdan foydalanishga ruxsat berilmagan.\n"
            "Iltimos, bot egasiga murojaat qiling.\n\n"
            f"Sizning Telegram ID: `{user_id}`"
        )
        return
    
    db.register_user_if_not_exists(user_id)
    
    greeting = (
        f"👋 **Assalomu alaykum, {message.from_user.first_name}!**\n\n"
        f"Ingliz tili darslari uchun **Vazifa Yordamchisi** botiga xush kelibsiz!\n\n"
        f"Bu bot orqali guruhlarga vazifalarni avtomat yuborishni yoki "
        f"o'zingiz uchun shaxsiy eslatmalarni sozlashingiz mumkin.\n\n"
        f"⚙️ **Iltimos, bot rejimini tanlang:**"
    )
    await message.answer(greeting, reply_markup=kb.get_mode_selection_keyboard())

# --- MODE SELECTION HANDLER ---
@router.callback_query(F.data.startswith("set_mode:"))
async def set_mode_callback(callback: CallbackQuery, state: FSMContext):
    """Sets the user mode and guides them to the main menu."""
    if not await check_auth(callback):
        return
    await state.clear()
    mode = callback.data.split(":")[1]
    user_id = callback.from_user.id
    db.set_user_mode(user_id, mode)
    owner = db.is_owner(user_id)
    
    if mode == "simple":
        msg = (
            "⏰ **Oddiy rejim faollashtirildi!**\n\n"
            "Bu rejimda bot faqat sizga shaxsiy eslatmalarni yuboradi (masalan, 'Vazifa yozishni unutma').\n"
            "Hech qanday guruh yoki murakkab sozlamalar shart emas."
        )
        await callback.message.answer(msg, reply_markup=kb.get_simple_main_menu(is_owner=owner))
    else:
        msg = (
            "🏫 **Murakkab rejim faollashtirildi!**\n\n"
            "Bu rejimda guruhlarni boshqarishingiz, Telegram guruhlarni ulashingiz "
            "va darslar uchun vazifalarni oldindan rejalashtirishingiz mumkin."
        )
        await callback.message.answer(msg, reply_markup=kb.get_complex_main_menu(is_owner=owner))
        
    await callback.answer("Rejim saqlandi!")
    await callback.message.delete()

# --- RE-ROUTE HOME / SETTINGS BUTTON ---
@router.message(F.text == "⚙️ Rejimni o'zgartirish")
async def change_mode_button(message: Message, state: FSMContext):
    if not await check_auth(message):
        return
    await state.clear()
    await message.answer(
        "⚙️ **Bot rejimini qaytadan tanlashingiz mumkin:**",
        reply_markup=kb.get_mode_selection_keyboard()
    )


# =====================================================================
#                     👑 OWNER / ADMIN PANEL
# =====================================================================

@router.message(F.text == "👑 Admin Panel")
async def owner_panel_button(message: Message, state: FSMContext):
    """Shows the admin panel to the owner."""
    if not db.is_owner(message.from_user.id):
        await message.answer("🚫 Bu bo'lim faqat bot egasi uchun!")
        return
    await state.clear()
    
    teachers = db.get_all_teachers()
    msg = (
        "👑 **Admin Panel**\n\n"
        f"👨‍🏫 Ro'yxatdagi o'qituvchilar soni: **{len(teachers)}**\n\n"
        "Quyidagi amallarni bajaring:"
    )
    await message.answer(msg, reply_markup=kb.get_owner_panel_keyboard())

@router.callback_query(F.data == "owner:panel")
async def owner_panel_callback(callback: CallbackQuery, state: FSMContext):
    """Shows the admin panel to the owner."""
    if not db.is_owner(callback.from_user.id):
        await callback.answer("Bu bo'lim faqat bot egasi uchun!", show_alert=True)
        return
    await state.clear()
    
    teachers = db.get_all_teachers()
    msg = (
        "👑 **Admin Panel**\n\n"
        f"👨‍🏫 Ro'yxatdagi o'qituvchilar soni: **{len(teachers)}**\n\n"
        "Quyidagi amallarni bajaring:"
    )
    await callback.message.edit_text(msg, reply_markup=kb.get_owner_panel_keyboard())

# --- LIST TEACHERS ---
@router.callback_query(F.data == "owner:teachers")
async def list_teachers_callback(callback: CallbackQuery, state: FSMContext):
    if not db.is_owner(callback.from_user.id):
        await callback.answer("Ruxsat yo'q!", show_alert=True)
        return
    await state.clear()
    
    teachers = db.get_all_teachers()
    if not teachers:
        msg = "ℹ️ Hali hech qanday o'qituvchi qo'shilmagan.\n\nO'qituvchi qo'shish uchun quyidagi tugmani bosing:"
    else:
        msg = (
            "👨‍🏫 **O'qituvchilar ro'yxati:**\n\n"
            "Tafsilotlar yoki o'chirish uchun kerakli o'qituvchini tanlang:"
        )
    await callback.message.edit_text(msg, reply_markup=kb.get_teachers_list_keyboard(teachers))

# --- VIEW TEACHER DETAIL ---
@router.callback_query(F.data.startswith("owner:view_t:"))
async def view_teacher_callback(callback: CallbackQuery, state: FSMContext):
    if not db.is_owner(callback.from_user.id):
        await callback.answer("Ruxsat yo'q!", show_alert=True)
        return
    await state.clear()
    
    teacher_id = int(callback.data.split(":")[2])
    teacher = db.get_teacher(teacher_id)
    
    if not teacher:
        await callback.answer("O'qituvchi topilmadi!", show_alert=True)
        return
    
    # Count teacher's data
    classes = db.get_classes(teacher_id)
    reminders = db.get_reminders(teacher_id)
    
    status = "🟢 Faol" if teacher.get('is_active', 1) else "🔴 Nofaol"
    msg = (
        f"👨‍🏫 **O'qituvchi tafsilotlari:**\n\n"
        f"👤 **Ismi:** {teacher['full_name']}\n"
        f"🆔 **Telegram ID:** `{teacher['user_id']}`\n"
        f"📊 **Holati:** {status}\n"
        f"📅 **Qo'shilgan:** {teacher.get('added_at', 'Noma`lum')}\n\n"
        f"📈 **Statistika:**\n"
        f"   🏫 Guruhlar: {len(classes)}\n"
        f"   ⏰ Eslatmalar: {len(reminders)}"
    )
    await callback.message.edit_text(msg, reply_markup=kb.get_teacher_detail_keyboard(teacher_id))

# --- ADD TEACHER FLOW ---
@router.callback_query(F.data == "owner:add_teacher")
async def add_teacher_start_callback(callback: CallbackQuery, state: FSMContext):
    if not db.is_owner(callback.from_user.id):
        await callback.answer("Ruxsat yo'q!", show_alert=True)
        return
    
    await callback.message.answer(
        "👨‍🏫 **O'qituvchining Telegram User ID sini kiriting:**\n\n"
        "⚠️ O'qituvchi o'z Telegram ID sini bilish uchun @userinfobot botiga /start yuborishi kerak.\n\n"
        "ID raqamni (masalan `123456789`) kiriting:",
        reply_markup=kb.get_cancel_keyboard()
    )
    await state.set_state(AddTeacherStates.waiting_for_user_id)
    await callback.answer()
    await callback.message.delete()

@router.message(AddTeacherStates.waiting_for_user_id)
async def add_teacher_id(message: Message, state: FSMContext):
    if not db.is_owner(message.from_user.id):
        await state.clear()
        return
    
    raw = message.text.strip()
    if not raw.isdigit():
        await message.answer(
            "❌ **Noto'g'ri ID!**\n"
            "Telegram User ID faqat raqamlardan iborat bo'ladi (masalan: `123456789`).\n"
            "Qaytadan kiriting:",
            reply_markup=kb.get_cancel_keyboard()
        )
        return
    
    teacher_id = int(raw)
    
    # Check if already exists
    existing = db.get_teacher(teacher_id)
    if existing:
        await message.answer(
            f"⚠️ **Bu o'qituvchi allaqachon ro'yxatda bor!**\n\n"
            f"👤 Ismi: **{existing['full_name']}**\n"
            f"🆔 ID: `{existing['user_id']}`",
            reply_markup=_get_main_menu(message.from_user.id)
        )
        await state.clear()
        return
    
    await state.update_data(teacher_user_id=teacher_id)
    await message.answer(
        "📝 **O'qituvchining to'liq ismini kiriting:**\n"
        "(Masalan: `Aliyev Sardor`)",
        reply_markup=kb.get_cancel_keyboard()
    )
    await state.set_state(AddTeacherStates.waiting_for_name)

@router.message(AddTeacherStates.waiting_for_name)
async def add_teacher_name(message: Message, state: FSMContext):
    if not db.is_owner(message.from_user.id):
        await state.clear()
        return
    
    full_name = message.text.strip()
    data = await state.get_data()
    teacher_id = data['teacher_user_id']
    
    db.add_teacher(teacher_id, full_name)
    await state.clear()
    
    await message.answer(
        f"✅ **O'qituvchi muvaffaqiyatli qo'shildi!**\n\n"
        f"👤 Ismi: **{full_name}**\n"
        f"🆔 Telegram ID: `{teacher_id}`\n\n"
        f"Endi bu o'qituvchi botdan foydalana oladi.",
        reply_markup=_get_main_menu(message.from_user.id)
    )

# --- DELETE TEACHER ---
@router.callback_query(F.data.startswith("owner:del_t:"))
async def delete_teacher_confirm_callback(callback: CallbackQuery, state: FSMContext):
    if not db.is_owner(callback.from_user.id):
        await callback.answer("Ruxsat yo'q!", show_alert=True)
        return
    await state.clear()
    
    teacher_id = int(callback.data.split(":")[2])
    teacher = db.get_teacher(teacher_id)
    
    if not teacher:
        await callback.answer("O'qituvchi topilmadi!", show_alert=True)
        return
    
    msg = (
        f"⚠️ **DIQQAT!**\n\n"
        f"Siz **{teacher['full_name']}** (ID: `{teacher_id}`) o'qituvchisini o'chirmoqchisiz.\n\n"
        f"⚠️ O'qituvchi o'chirilsa, uning barcha guruhlari, eslatmalari "
        f"va rejalashtirilgan vazifalari ham o'chib ketadi!\n\n"
        f"Rostdan ham o'chirmoqchimisiz?"
    )
    await callback.message.edit_text(msg, reply_markup=kb.get_confirm_delete_teacher_keyboard(teacher_id))

@router.callback_query(F.data.startswith("owner:del_t_conf:"))
async def delete_teacher_execute_callback(callback: CallbackQuery, state: FSMContext):
    if not db.is_owner(callback.from_user.id):
        await callback.answer("Ruxsat yo'q!", show_alert=True)
        return
    await state.clear()
    
    teacher_id = int(callback.data.split(":")[2])
    teacher = db.get_teacher(teacher_id)
    teacher_name = teacher['full_name'] if teacher else "Noma'lum"
    
    db.remove_teacher(teacher_id)
    await callback.answer(f"{teacher_name} o'chirildi!")
    
    # Refresh list
    teachers = db.get_all_teachers()
    if teachers:
        msg = "👨‍🏫 **O'qituvchilar ro'yxati:**\n\nTafsilotlar yoki o'chirish uchun kerakli o'qituvchini tanlang:"
    else:
        msg = "ℹ️ Hali hech qanday o'qituvchi qo'shilmagan.\nO'qituvchi qo'shish uchun quyidagi tugmani bosing:"
    await callback.message.edit_text(msg, reply_markup=kb.get_teachers_list_keyboard(teachers))

# --- BACK TO MAIN FROM OWNER PANEL ---
@router.callback_query(F.data == "owner:back_menu")
async def owner_back_to_menu_callback(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    user_id = callback.from_user.id
    await callback.message.answer(
        "🏠 Bosh menyu. Kerakli bo'limni tanlang:",
        reply_markup=_get_main_menu(user_id)
    )
    await callback.message.delete()
    await callback.answer()


# =====================================================================
#                        ⏰ ODDIIY REJIM (SIMPLE MODE)
# =====================================================================

# --- LIST REMINDERS ---
@router.message(F.text == "📋 Eslatmalarim")
async def list_reminders_button(message: Message, state: FSMContext):
    if not await check_auth(message):
        return
    await state.clear()
    user_id = message.from_user.id
    reminders = db.get_reminders(user_id)
    
    if not reminders:
        await message.answer(
            "ℹ️ Hali hech qanday shaxsiy eslatma yaratilmagan.",
            reply_markup=_get_main_menu(user_id)
        )
        return
        
    msg = "📋 **Sizning shaxsiy eslatmalaringiz:**\n\nBatafsil ma'lumot olish yoki o'chirish uchun kerakli eslatmani bosing:"
    await message.answer(msg, reply_markup=kb.get_reminders_list_keyboard(reminders))

@router.callback_query(F.data == "rem_list")
async def list_reminders_callback(callback: CallbackQuery, state: FSMContext):
    if not await check_auth(callback):
        return
    await state.clear()
    user_id = callback.from_user.id
    reminders = db.get_reminders(user_id)
    
    if not reminders:
        await callback.message.edit_text("ℹ️ Hali hech qanday shaxsiy eslatma yaratilmagan.", reply_markup=kb.get_reminders_list_keyboard([]))
        return
        
    msg = "📋 **Sizning shaxsiy eslatmalaringiz:**\n\nBatafsil ma'lumot olish yoki o'chirish uchun kerakli eslatmani bosing:"
    await callback.message.edit_text(msg, reply_markup=kb.get_reminders_list_keyboard(reminders))

# --- VIEW REMINDER ---
@router.callback_query(F.data.startswith("rem:view:"))
async def view_reminder_callback(callback: CallbackQuery, state: FSMContext):
    if not await check_auth(callback):
        return
    await state.clear()
    reminder_id = int(callback.data.split(":")[2])
    user_id = callback.from_user.id
    rem = db.get_reminder(reminder_id, user_id)
    
    if not rem:
        await callback.answer("Eslatma topilmadi!", show_alert=True)
        return
        
    msg = (
        f"⏰ **Eslatma Tafsilotlari:**\n\n"
        f"📝 **Matn:** {rem['reminder_text']}\n"
        f"⏰ **Vaqt:** {rem['reminder_time']}\n"
        f"🟢 **Holati:** Faol"
    )
    await callback.message.edit_text(msg, reply_markup=kb.get_reminder_detail_keyboard(reminder_id))

# --- DELETE REMINDER ---
@router.callback_query(F.data.startswith("rem:del:"))
async def delete_reminder_callback(callback: CallbackQuery, state: FSMContext):
    if not await check_auth(callback):
        return
    await state.clear()
    reminder_id = int(callback.data.split(":")[2])
    user_id = callback.from_user.id
    
    db.delete_reminder(reminder_id, user_id)
    await callback.answer("Eslatma o'chirildi!")
    
    # Refresh list
    reminders = db.get_reminders(user_id)
    if reminders:
        await callback.message.edit_text(
            "📋 **Sizning shaxsiy eslatmalaringiz:**\n\nBatafsil ma'lumot olish yoki o'chirish uchun kerakli eslatmani bosing:",
            reply_markup=kb.get_reminders_list_keyboard(reminders)
        )
    else:
        await callback.message.edit_text("ℹ️ Hali hech qanday shaxsiy eslatma yaratilmagan.", reply_markup=kb.get_reminders_list_keyboard([]))

# --- ADD REMINDER ---
@router.message(F.text == "➕ Yangi Eslatma")
async def add_reminder_button(message: Message, state: FSMContext):
    if not await check_auth(message):
        return
    await state.clear()
    await message.answer(
        "📝 **Eslatma matnini kiriting:**\n"
        "(Masalan: 'Homework yuborishni unutmang')",
        reply_markup=kb.get_cancel_keyboard()
    )
    await state.set_state(SimpleReminderStates.waiting_for_text)

@router.message(SimpleReminderStates.waiting_for_text)
async def add_reminder_text(message: Message, state: FSMContext):
    await state.update_data(reminder_text=message.text)
    await message.answer(
        "⏰ **Eslatma yuboriladigan vaqtni kiriting (HH:MM formatda):**\n"
        "Masalan: `06:00` yoki `18:30`",
        reply_markup=kb.get_cancel_keyboard()
    )
    await state.set_state(SimpleReminderStates.waiting_for_time)

@router.message(SimpleReminderStates.waiting_for_time)
async def add_reminder_time(message: Message, state: FSMContext):
    time_str = message.text.strip()
    if not validate_time(time_str):
        await message.answer(
            "❌ **Vaqt formati noto'g'ri!**\n"
            "Iltimos, vaqtni `HH:MM` formatida kiriting (masalan, `07:15`, `22:00`):",
            reply_markup=kb.get_cancel_keyboard()
        )
        return
        
    formatted_t = format_time(time_str)
    data = await state.get_data()
    user_id = message.from_user.id
    
    db.add_reminder(user_id, data['reminder_text'], formatted_t)
    await state.clear()
    
    await message.answer(
        f"✅ **Eslatma muvaffaqiyatli saqlandi!**\n\n"
        f"📝 Matn: **{data['reminder_text']}**\n"
        f"⏰ Vaqt: **{formatted_t}**\n"
        f"Har kuni ushbu vaqtda sizga xabar yuboriladi.",
        reply_markup=_get_main_menu(user_id)
    )


# =====================================================================
#                      🏫 MURAKKAB REJIM (COMPLEX MODE)
# =====================================================================

# --- LIST CLASSES ---
@router.message(F.text == "🏫 Guruhlarim")
async def list_classes_button(message: Message, state: FSMContext):
    if not await check_auth(message):
        return
    await state.clear()
    user_id = message.from_user.id
    classes = db.get_classes(user_id)
    
    if not classes:
        msg = (
            "ℹ️ Hali hech qanday guruh qo'shilmagan.\n\n"
            "Guruh qo'shish uchun quyidagi tugmani bosing:"
        )
        await message.answer(msg, reply_markup=kb.get_classes_list_keyboard([]))
        return
        
    msg = "🏫 **Sizning dars guruhlaringiz:**\n\nBoshqarish uchun kerakli guruhni tanlang:"
    await message.answer(msg, reply_markup=kb.get_classes_list_keyboard(classes))

@router.callback_query(F.data == "class_list")
async def list_classes_callback(callback: CallbackQuery, state: FSMContext):
    if not await check_auth(callback):
        return
    await state.clear()
    user_id = callback.from_user.id
    classes = db.get_classes(user_id)
    
    if not classes:
        msg = "ℹ️ Hali hech qanday guruh qo'shilmagan.\nGuruh qo'shish uchun pastdagi tugmani bosing:"
        await callback.message.edit_text(msg, reply_markup=kb.get_classes_list_keyboard([]))
        return
        
    msg = "🏫 **Sizning dars guruhlaringiz:**\n\nBoshqarish uchun kerakli guruhni tanlang:"
    await callback.message.edit_text(msg, reply_markup=kb.get_classes_list_keyboard(classes))

# --- VIEW CLASS DASHBOARD ---
@router.callback_query(F.data.startswith("class:view:"))
async def view_class_callback(callback: CallbackQuery, state: FSMContext):
    if not await check_auth(callback):
        return
    await state.clear()
    class_id = int(callback.data.split(":")[2])
    user_id = callback.from_user.id
    cls = db.get_class(class_id, user_id)
    
    if not cls:
        await callback.answer("Guruh topilmadi!", show_alert=True)
        return
        
    topic_str = f"`{cls['telegram_topic_id']}`" if cls.get('telegram_topic_id') else "Yo'q (Umumiy chat)"
    msg = (
        f"🏫 **Guruh boshqaruv paneli:**\n\n"
        f"📌 **Nomi:** {cls['class_name']}\n"
        f"🔗 **Telegram Chat ID:** `{cls['telegram_chat_id']}`\n"
        f"💬 **Topic ID:** {topic_str}\n"
        f"⏰ **Vazifa yuborish vaqti:** {cls['homework_send_time']}\n"
        f"🔔 **Ustozga eslatma vaqti:** {cls['teacher_reminder_time']}\n"
        f"🟢 **Holati:** Faol"
    )
    await callback.message.edit_text(msg, reply_markup=kb.get_class_dashboard_keyboard(class_id))

# --- ADD CLASS ---
@router.callback_query(F.data == "class:add")
async def add_class_callback(callback: CallbackQuery, state: FSMContext):
    if not await check_auth(callback):
        return
    await state.clear()
    await callback.message.answer(
        "🏫 **Guruh/Dars nomini kiriting:**\n"
        "Masalan: `Monday-Wednesday-Friday 15:30-17:00`",
        reply_markup=kb.get_cancel_keyboard()
    )
    await state.set_state(ClassStates.waiting_for_name)
    await callback.answer()
    await callback.message.delete()

@router.message(ClassStates.waiting_for_name)
async def add_class_name(message: Message, state: FSMContext):
    await state.update_data(class_name=message.text.strip())
    
    guide_text = (
        "🔗 **Telegram guruh yoki kanal ID sini kiriting:**\n\n"
        "⚠️ **DIQQAT: Guruh ulanishi uchun qo'llanma:**\n"
        "1️⃣ Avval ushbu botni o'sha guruh yoki kanalga **Administrator** sifatida qo'shing.\n"
        "2️⃣ Botga **xabar yuborish (Send Messages)** huquqini bering.\n"
        "3️⃣ Guruhning Chat ID sini olish uchun:\n"
        "   - Guruhdan bitta xabarni [@userinfobot](https://t.me/userinfobot) botiga forward qiling va guruh ID sini (odatda `-` bilan boshlanadigan raqam) nusxalab oling.\n"
        "   - Yoki ommaviy kanal bo'lsa, username'ni yozing (masalan, `@my_channel_username`).\n\n"
        "Guruh/Kanal ID sini pastda kiriting:"
    )
    await message.answer(guide_text, parse_mode="Markdown", reply_markup=kb.get_cancel_keyboard(), disable_web_page_preview=True)
    await state.set_state(ClassStates.waiting_for_chat_id)

@router.message(ClassStates.waiting_for_chat_id)
async def add_class_chat_id(message: Message, state: FSMContext):
    chat_id = message.text.strip()
    
    # Basic validation
    if not (chat_id.startswith("-") or chat_id.startswith("@")) or len(chat_id) < 4:
        await message.answer(
            "❌ **Chat ID noto'g'ri formatda!**\n"
            "Guruh ID `-` belgisi bilan boshlanishi kerak (masalan, `-100123456789`) yoki kanal `@` bilan (masalan, `@kanal_nomi`).\n\n"
            "Iltimos, chat ID ni qaytadan kiriting:",
            reply_markup=kb.get_cancel_keyboard()
        )
        return
        
    await state.update_data(class_chat_id=chat_id)
    
    guide_text = (
        "💬 **Guruh/Kanalda Mavzular (Topics) bormi?**\n\n"
        "Agar guruhingizda mavzular (topics) yoqilgan bo'lsa, uyga vazifa yuboriladigan topicning **ID (Thread ID)** raqamini kiriting.\n"
        "*(Buni bilish uchun bot qo'shilgan guruhdagi o'sha topic havolasini (link) nusxalashingiz mumkin. Uning oxirida raqam bo'ladi, masalan `https://t.me/c/12345/678` - bu yerda `678` topic ID bo'ladi)*.\n\n"
        "Mavzular yo'q bo'lsa, yoki umumiy guruhga yuborilishi kerak bo'lsa, **'O'tkazib yuborish'** tugmasini bosing:"
    )
    await message.answer(guide_text, reply_markup=kb.get_skip_keyboard())
    await state.set_state(ClassStates.waiting_for_topic_id)

# --- SAVE CLASS HANDLERS (WITH/WITHOUT TOPIC ID) ---
async def _save_class_and_respond(message_or_callback, state: FSMContext, topic_id: Optional[int]):
    data = await state.get_data()
    user_id = message_or_callback.from_user.id
    
    # Save with custom topic id
    db.add_class(
        user_id=user_id,
        name=data['class_name'],
        chat_id=data['class_chat_id'],
        topic_id=topic_id,
        send_time='08:00',
        reminder_time='06:00'
    )
    await state.clear()
    
    topic_str = f"`{topic_id}`" if topic_id else "Yo'q (Umumiy chat)"
    success_msg = (
        f"✅ **Guruh muvaffaqiyatli qo'shildi!**\n\n"
        f"🏫 Nomi: **{data['class_name']}**\n"
        f"🔗 Chat ID: `{data['class_chat_id']}`\n"
        f"💬 Topic ID: {topic_str}\n"
        f"⏰ Vazifa yuborish vaqti: **08:00** (default)\n"
        f"🔔 Ustozga eslatma vaqti: **06:00** (default)\n\n"
        f"Vaqtlarni, ID larni va mavzularni istalgan vaqtda Guruh panelidan o'zgartirishingiz mumkin."
    )
    if isinstance(message_or_callback, CallbackQuery):
        await message_or_callback.message.answer(success_msg, reply_markup=_get_main_menu(user_id))
    else:
        await message_or_callback.answer(success_msg, reply_markup=_get_main_menu(user_id))

@router.callback_query(ClassStates.waiting_for_topic_id, F.data == "class:skip_topic")
async def add_class_skip_topic(callback: CallbackQuery, state: FSMContext):
    await _save_class_and_respond(callback, state, topic_id=None)
    await callback.answer()
    await callback.message.delete()

@router.message(ClassStates.waiting_for_topic_id)
async def add_class_with_topic(message: Message, state: FSMContext):
    raw_text = message.text.strip()
    if not raw_text.isdigit():
        await message.answer(
            "❌ **Noto'g'ri ID format!**\n"
            "Topic ID faqat raqamlardan iborat bo'ladi (masalan, `678`).\n"
            "Agar mavzu bo'lmasa, pastdagi 'O'tkazib yuborish' tugmasini bosing yoki ID ni to'g'ri yozing:",
            reply_markup=kb.get_skip_keyboard()
        )
        return
        
    topic_id = int(raw_text)
    await _save_class_and_respond(message, state, topic_id=topic_id)

# --- DELETE CLASS FLOW ---
@router.callback_query(F.data.startswith("class:del:"))
async def delete_class_confirm_callback(callback: CallbackQuery, state: FSMContext):
    if not await check_auth(callback):
        return
    await state.clear()
    class_id = int(callback.data.split(":")[2])
    user_id = callback.from_user.id
    cls = db.get_class(class_id, user_id)
    
    if not cls:
        await callback.answer("Guruh topilmadi!", show_alert=True)
        return
        
    msg = (
        f"⚠️ **DIQQAT!**\n\n"
        f"Siz **{cls['class_name']}** guruhini o'chirmoqchisiz. "
        f"Guruh o'chirilishi bilan unga rejalashtirilgan barcha vazifalar ham o'chib ketadi!\n\n"
        f"Rostdan ham ushbu guruhni o'chirmoqchimisiz?"
    )
    await callback.message.edit_text(msg, reply_markup=kb.get_confirm_delete_class_keyboard(class_id))

@router.callback_query(F.data.startswith("class:del_conf:"))
async def delete_class_execute_callback(callback: CallbackQuery, state: FSMContext):
    if not await check_auth(callback):
        return
    await state.clear()
    class_id = int(callback.data.split(":")[2])
    user_id = callback.from_user.id
    
    db.delete_class(class_id, user_id)
    await callback.answer("Guruh o'chirildi!")
    
    # Redirect to list
    classes = db.get_classes(user_id)
    if classes:
        await callback.message.edit_text(
            "🏫 **Sizning dars guruhlaringiz:**\n\nBoshqarish uchun kerakli guruhni tanlang:",
            reply_markup=kb.get_classes_list_keyboard(classes)
        )
    else:
        await callback.message.edit_text(
            "ℹ️ Hali hech qanday guruh qo'shilmagan.\nGuruh qo'shish uchun pastdagi tugmani bosing:",
            reply_markup=kb.get_classes_list_keyboard([])
        )

# --- EDIT CLASS MENU ---
@router.callback_query(F.data.startswith("class:edit:"))
async def edit_class_callback(callback: CallbackQuery, state: FSMContext):
    if not await check_auth(callback):
        return
    await state.clear()
    class_id = int(callback.data.split(":")[2])
    user_id = callback.from_user.id
    cls = db.get_class(class_id, user_id)
    
    if not cls:
        await callback.answer("Guruh topilmadi!", show_alert=True)
        return
        
    msg = (
        f"📝 **Guruhni tahrirlash:**\n"
        f"Guruh: **{cls['class_name']}**\n\n"
        f"Nimani o'zgartirmoqchisiz? Kerakli bo'limni tanlang:"
    )
    await callback.message.edit_text(msg, reply_markup=kb.get_class_edit_keyboard(class_id))

# --- EDIT CLASS NAME FLOW ---
@router.callback_query(F.data.startswith("class:edit_name:"))
async def edit_class_name_callback(callback: CallbackQuery, state: FSMContext):
    if not await check_auth(callback):
        return
    class_id = int(callback.data.split(":")[2])
    await state.update_data(edit_class_id=class_id)
    
    await callback.message.answer(
        "📝 **Guruh uchun yangi nom kiriting:**",
        reply_markup=kb.get_cancel_keyboard()
    )
    await state.set_state(ClassEditStates.waiting_for_new_name)
    await callback.answer()
    await callback.message.delete()

@router.message(ClassEditStates.waiting_for_new_name)
async def edit_class_name_execute(message: Message, state: FSMContext):
    new_name = message.text.strip()
    data = await state.get_data()
    class_id = data['edit_class_id']
    user_id = message.from_user.id
    
    cls = db.get_class(class_id, user_id)
    if cls:
        db.update_class(
            class_id=class_id,
            user_id=user_id,
            name=new_name,
            chat_id=cls['telegram_chat_id'],
            topic_id=cls['telegram_topic_id'],
            send_time=cls['homework_send_time'],
            reminder_time=cls['teacher_reminder_time']
        )
        await message.answer(
            f"✅ Guruh nomi muvaffaqiyatli o'zgartirildi!\n\nYangi nom: **{new_name}**",
            reply_markup=_get_main_menu(user_id)
        )
    await state.clear()

# --- EDIT CLASS CHAT ID FLOW ---
@router.callback_query(F.data.startswith("class:edit_chat:"))
async def edit_class_chat_callback(callback: CallbackQuery, state: FSMContext):
    if not await check_auth(callback):
        return
    class_id = int(callback.data.split(":")[2])
    await state.update_data(edit_class_id=class_id)
    
    await callback.message.answer(
        "🔗 **Yangi Telegram Chat ID yoki kanal username'ni kiriting:**\n"
        "(Masalan: `-100987654321` yoki `@yangi_kanal`)",
        reply_markup=kb.get_cancel_keyboard()
    )
    await state.set_state(ClassEditStates.waiting_for_new_chat_id)
    await callback.answer()
    await callback.message.delete()

@router.message(ClassEditStates.waiting_for_new_chat_id)
async def edit_class_chat_execute(message: Message, state: FSMContext):
    chat_id = message.text.strip()
    if not (chat_id.startswith("-") or chat_id.startswith("@")) or len(chat_id) < 4:
        await message.answer(
            "❌ **ID formati noto'g'ri!** ID `-` yoki `@` bilan boshlanishi kerak. Qaytadan kiriting:",
            reply_markup=kb.get_cancel_keyboard()
        )
        return
        
    data = await state.get_data()
    class_id = data['edit_class_id']
    user_id = message.from_user.id
    
    cls = db.get_class(class_id, user_id)
    if cls:
        db.update_class(
            class_id=class_id,
            user_id=user_id,
            name=cls['class_name'],
            chat_id=chat_id,
            topic_id=cls['telegram_topic_id'],
            send_time=cls['homework_send_time'],
            reminder_time=cls['teacher_reminder_time']
        )
        await message.answer(
            f"✅ Telegram Chat ID yangilandi!\n\nYangi ID: `{chat_id}`",
            reply_markup=_get_main_menu(user_id)
        )
    await state.clear()

# --- EDIT CLASS TOPIC ID FLOW ---
@router.callback_query(F.data.startswith("class:edit_topic:"))
async def edit_class_topic_callback(callback: CallbackQuery, state: FSMContext):
    if not await check_auth(callback):
        return
    class_id = int(callback.data.split(":")[2])
    await state.update_data(edit_class_id=class_id)
    
    cls = db.get_class(class_id, callback.from_user.id)
    current_topic = cls.get('telegram_topic_id') if cls else None
    current_str = f"Hozirgi Topic ID: `{current_topic}`" if current_topic else "Hozircha topic belgilanmagan (xabarlar umumiy chatga boradi)."
    
    guide_text = (
        f"💬 **Yangi Topic (Mavzu) ID kiriting:**\n\n"
        f"📌 {current_str}\n\n"
        f"Yangi Topic ID ni kiriting (faqat raqamlar, masalan `678`).\n"
        f"Mavzuni olib tashlash (xabarlarni umumiy chatga yuborish) uchun `0` raqamini kiriting:"
    )
    await callback.message.answer(guide_text, reply_markup=kb.get_cancel_keyboard())
    await state.set_state(ClassEditStates.waiting_for_new_topic_id)
    await callback.answer()
    await callback.message.delete()

@router.message(ClassEditStates.waiting_for_new_topic_id)
async def edit_class_topic_execute(message: Message, state: FSMContext):
    raw_text = message.text.strip()
    if not raw_text.isdigit():
        await message.answer(
            "❌ **ID formati noto'g'ri!** Topic ID faqat raqamlardan iborat bo'lishi kerak. Qaytadan kiriting:",
            reply_markup=kb.get_cancel_keyboard()
        )
        return
        
    val = int(raw_text)
    topic_id = None if val == 0 else val
    
    data = await state.get_data()
    class_id = data['edit_class_id']
    user_id = message.from_user.id
    
    cls = db.get_class(class_id, user_id)
    if cls:
        db.update_class(
            class_id=class_id,
            user_id=user_id,
            name=cls['class_name'],
            chat_id=cls['telegram_chat_id'],
            topic_id=topic_id,
            send_time=cls['homework_send_time'],
            reminder_time=cls['teacher_reminder_time']
        )
        topic_str = f"`{topic_id}`" if topic_id else "O'chirildi (Umumiy chat)"
        await message.answer(
            f"✅ Topic (Mavzu) ID muvaffaqiyatli yangilandi!\n\nYangi Topic ID: {topic_str}",
            reply_markup=_get_main_menu(user_id)
        )
    await state.clear()

# --- EDIT SEND TIME FLOW ---
@router.callback_query(F.data.startswith("class:edit_stime:"))
async def edit_class_stime_callback(callback: CallbackQuery, state: FSMContext):
    if not await check_auth(callback):
        return
    class_id = int(callback.data.split(":")[2])
    await state.update_data(edit_class_id=class_id)
    
    await callback.message.answer(
        "⏰ **Vazifa guruhga yuboriladigan vaqtni kiriting (HH:MM formatda):**\n"
        "Masalan: `08:00` yoki `15:30`",
        reply_markup=kb.get_cancel_keyboard()
    )
    await state.set_state(ClassEditStates.waiting_for_new_send_time)
    await callback.answer()
    await callback.message.delete()

@router.message(ClassEditStates.waiting_for_new_send_time)
async def edit_class_stime_execute(message: Message, state: FSMContext):
    time_str = message.text.strip()
    if not validate_time(time_str):
        await message.answer(
            "❌ **Noto'g'ri vaqt formati!** Iltimos `HH:MM` formatida kiriting (masalan, `08:00`):",
            reply_markup=kb.get_cancel_keyboard()
        )
        return
        
    formatted_t = format_time(time_str)
    data = await state.get_data()
    class_id = data['edit_class_id']
    user_id = message.from_user.id
    
    cls = db.get_class(class_id, user_id)
    if cls:
        db.update_class(
            class_id=class_id,
            user_id=user_id,
            name=cls['class_name'],
            chat_id=cls['telegram_chat_id'],
            topic_id=cls['telegram_topic_id'],
            send_time=formatted_t,
            reminder_time=cls['teacher_reminder_time']
        )
        await message.answer(
            f"✅ Vazifa avtomat yuborilish vaqti o'zgartirildi!\n\nYangi vaqt: **{formatted_t}**",
            reply_markup=_get_main_menu(user_id)
        )
    await state.clear()

# --- EDIT REMINDER TIME FLOW ---
@router.callback_query(F.data.startswith("class:edit_rtime:"))
async def edit_class_rtime_callback(callback: CallbackQuery, state: FSMContext):
    if not await check_auth(callback):
        return
    class_id = int(callback.data.split(":")[2])
    await state.update_data(edit_class_id=class_id)
    
    await callback.message.answer(
        "🔔 **Ustozga (sizga) eslatma yuboriladigan vaqtni kiriting (HH:MM formatda):**\n"
        "Masalan: `06:00` yoki `07:30`",
        reply_markup=kb.get_cancel_keyboard()
    )
    await state.set_state(ClassEditStates.waiting_for_new_reminder_time)
    await callback.answer()
    await callback.message.delete()

@router.message(ClassEditStates.waiting_for_new_reminder_time)
async def edit_class_rtime_execute(message: Message, state: FSMContext):
    time_str = message.text.strip()
    if not validate_time(time_str):
        await message.answer(
            "❌ **Noto'g'ri vaqt formati!** Iltimos `HH:MM` formatida kiriting (masalan, `06:00`):",
            reply_markup=kb.get_cancel_keyboard()
        )
        return
        
    formatted_t = format_time(time_str)
    data = await state.get_data()
    class_id = data['edit_class_id']
    user_id = message.from_user.id
    
    cls = db.get_class(class_id, user_id)
    if cls:
        db.update_class(
            class_id=class_id,
            user_id=user_id,
            name=cls['class_name'],
            chat_id=cls['telegram_chat_id'],
            topic_id=cls['telegram_topic_id'],
            send_time=cls['homework_send_time'],
            reminder_time=formatted_t
        )
        await message.answer(
            f"✅ Ustozga eslatma berish vaqti o'zgartirildi!\n\nYangi vaqt: **{formatted_t}**",
            reply_markup=_get_main_menu(user_id)
        )
    await state.clear()


# =====================================================================
#                    📚 UYGA VAZIFA REJALASHTIRISH (HOMEWORK)
# =====================================================================

# --- QUICK ROUTE FROM MAIN MENU FOR HOMEWORK ---
@router.message(F.text == "📚 Vazifa Rejalashtirish")
async def shortcut_homework_planning(message: Message, state: FSMContext):
    if not await check_auth(message):
        return
    await state.clear()
    user_id = message.from_user.id
    classes = db.get_classes(user_id)
    
    if not classes:
        await message.answer(
            "⚠️ Hali guruhlar qo'shilmagan! Avval **Guruhlarim** bo'limida guruh qo'shing.",
            reply_markup=_get_main_menu(user_id)
        )
        return
        
    msg = "📚 **Qaysi guruh uchun vazifa rejalashtirmoqchisiz?**"
    await message.answer(msg, reply_markup=kb.get_classes_list_keyboard(classes))

# --- LIST SCHEDULED HOMEWORKS FOR CLASS ---
@router.callback_query(F.data.startswith("hw:list:"))
async def list_homeworks_callback(callback: CallbackQuery, state: FSMContext):
    if not await check_auth(callback):
        return
    await state.clear()
    class_id = int(callback.data.split(":")[2])
    user_id = callback.from_user.id
    
    cls = db.get_class(class_id, user_id)
    if not cls:
        await callback.answer("Guruh topilmadi!", show_alert=True)
        return
        
    homeworks = db.get_class_homeworks(class_id)
    msg = (
        f"📅 **{cls['class_name']}** guruhiga rejalashtirilgan vazifalar:\n"
        f"⏳ - Yuborilmagan, ✅ - Guruhga yuborilgan\n\n"
        f"Batafsil ko'rish yoki o'chirish uchun ustiga bosing:"
    )
    await callback.message.edit_text(msg, reply_markup=kb.get_homeworks_list_keyboard(homeworks, class_id))

# --- VIEW HOMEWORK DETAIL ---
@router.callback_query(F.data.startswith("hw:view:"))
async def view_homework_callback(callback: CallbackQuery, state: FSMContext):
    if not await check_auth(callback):
        return
    await state.clear()
    hw_id = int(callback.data.split(":")[2])
    hw = db.get_homework(hw_id)
    
    if not hw:
        await callback.answer("Vazifa topilmadi!", show_alert=True)
        return
        
    status_str = "✅ Yuborilgan" if hw['is_sent'] else "⏳ Kutilmoqda (Yuborilmagan)"
    msg = (
        f"📚 **Vazifa tafsilotlari:**\n\n"
        f"📅 **Yuborilish sanasi:** {hw['scheduled_date']}\n"
        f"🟢 **Holati:** {status_str}\n\n"
        f"📝 **Vazifa matni:**\n{hw['homework_text']}"
    )
    await callback.message.edit_text(msg, reply_markup=kb.get_homework_detail_keyboard(hw_id, hw['class_id']))

# --- DELETE HOMEWORK ---
@router.callback_query(F.data.startswith("hw:del:"))
async def delete_homework_callback(callback: CallbackQuery, state: FSMContext):
    if not await check_auth(callback):
        return
    await state.clear()
    hw_id = int(callback.data.split(":")[2])
    hw = db.get_homework(hw_id)
    
    if not hw:
        await callback.answer("Vazifa topilmadi!", show_alert=True)
        return
        
    class_id = hw['class_id']
    db.delete_homework(hw_id)
    await callback.answer("Rejalashtirilgan vazifa o'chirildi!")
    
    # Redirect back to homework list
    homeworks = db.get_class_homeworks(class_id)
    msg = f"📅 Guruhga rejalashtirilgan vazifalar ro'yxati:"
    await callback.message.edit_text(msg, reply_markup=kb.get_homeworks_list_keyboard(homeworks, class_id))

# --- ADD HOMEWORK FLOW ---
@router.callback_query(F.data.startswith("hw:add:"))
async def add_homework_callback(callback: CallbackQuery, state: FSMContext):
    if not await check_auth(callback):
        return
    await state.clear()
    class_id = int(callback.data.split(":")[2])
    await state.update_data(hw_class_id=class_id)
    
    msg = (
        "📅 **Vazifa yuboriladigan sanani kiriting:**\n\n"
        "Format: `YYYY-MM-DD` (Masalan: `2026-06-03`)\n"
        "Yoki tezkor kalit so'zlarni kiriting:\n"
        "👉 `bugun` - Bugungi kunga rejalashtirish\n"
        "👉 `ertaga` - Ertangi kunga rejalashtirish"
    )
    await callback.message.answer(msg, reply_markup=kb.get_cancel_keyboard())
    await state.set_state(HomeworkStates.waiting_for_date)
    await callback.answer()
    await callback.message.delete()

@router.message(HomeworkStates.waiting_for_date)
async def add_homework_date(message: Message, state: FSMContext):
    date_input = message.text.strip().lower()
    if not validate_date(date_input):
        await message.answer(
            "❌ **Sana formati noto'g'ri!**\n"
            "Iltimos, sanani `YYYY-MM-DD` formatida (masalan, `2026-06-05`) yoki `bugun`/`ertaga` deb kiriting:",
            reply_markup=kb.get_cancel_keyboard()
        )
        return
        
    parsed_date = parse_date(date_input)
    await state.update_data(hw_date=parsed_date)
    
    data = await state.get_data()
    class_id = data['hw_class_id']
    user_id = message.from_user.id
    cls = db.get_class(class_id, user_id)
    default_time = cls['homework_send_time'] if cls else '08:00'
    
    await message.answer(
        f"⏰ **Vazifa yuboriladigan vaqtni tanlang yoki kiriting:**\n\n"
        f"Guruhning standart yuborish vaqti: **{default_time}**\n\n"
        f"Boshqa vaqtda yuborish uchun pastdagi tugmani bosing yoki vaqtni o'zingiz yozing (HH:MM formatida, masalan `15:30`):",
        reply_markup=kb.get_homework_time_keyboard(default_time)
    )
    await state.set_state(HomeworkStates.waiting_for_time)

# --- HOMEWORK TIME SELECTION HANDLERS ---
@router.callback_query(HomeworkStates.waiting_for_time, F.data.startswith("hw:time_def:"))
async def add_homework_time_default(callback: CallbackQuery, state: FSMContext):
    def_time = callback.data.split(":")[2]
    await state.update_data(hw_time=def_time)
    
    await callback.message.answer(
        "📝 **Uyga vazifa matnini yozing:**\n"
        "(Vazifa matniga rasm, video linklar yoki chiroyli emoji formatlashlar qo'shishingiz mumkin)",
        reply_markup=kb.get_cancel_keyboard()
    )
    await state.set_state(HomeworkStates.waiting_for_text)
    await callback.answer()
    await callback.message.delete()

@router.callback_query(HomeworkStates.waiting_for_time, F.data == "hw:time_custom")
async def add_homework_time_custom_btn(callback: CallbackQuery, state: FSMContext):
    await callback.message.answer(
        "⏰ **Yuboriladigan yangi vaqtni kiriting (HH:MM formatda):**\n"
        "Masalan: `15:30` yoki `18:00`",
        reply_markup=kb.get_cancel_keyboard()
    )
    await callback.answer()
    await callback.message.delete()

@router.message(HomeworkStates.waiting_for_time)
async def add_homework_time_custom_text(message: Message, state: FSMContext):
    time_str = message.text.strip()
    if not validate_time(time_str):
        await message.answer(
            "❌ **Vaqt formati noto'g'ri!**\n"
            "Iltimos, vaqtni `HH:MM` formatida kiriting (masalan, `14:30`, `18:00`):",
            reply_markup=kb.get_cancel_keyboard()
        )
        return
        
    formatted_t = format_time(time_str)
    await state.update_data(hw_time=formatted_t)
    
    await message.answer(
        "📝 **Uyga vazifa matnini yozing:**\n"
        "(Vazifa matniga rasm, video linklar yoki chiroyli emoji formatlashlar qo'shishingiz mumkin)",
        reply_markup=kb.get_cancel_keyboard()
    )
    await state.set_state(HomeworkStates.waiting_for_text)

@router.message(HomeworkStates.waiting_for_text)
async def add_homework_text(message: Message, state: FSMContext):
    hw_text = message.text
    data = await state.get_data()
    class_id = data['hw_class_id']
    target_date = data['hw_date']
    hw_time = data.get('hw_time', '08:00')
    user_id = message.from_user.id
    
    db.add_homework(class_id, hw_text, target_date, hw_time)
    await state.clear()
    
    cls = db.get_class(class_id, user_id)
    class_name = cls['class_name'] if cls else "Noma'lum guruh"
    
    success_msg = (
        f"✅ **Uyga vazifa muvaffaqiyatli rejalashtirildi!**\n\n"
        f"🏫 Guruh: **{class_name}**\n"
        f"📅 Sana: **{target_date}**\n"
        f"⏰ Yuborish vaqti: **{hw_time}**\n\n"
        f"📝 **Vazifa matni:**\n{hw_text}"
    )
    await message.answer(success_msg, reply_markup=_get_main_menu(user_id))


# =====================================================================
#                    BACK TO MAIN MENUS
# =====================================================================

@router.callback_query(F.data == "menu_simple")
async def back_to_menu_simple_callback(callback: CallbackQuery, state: FSMContext):
    if not await check_auth(callback):
        return
    await state.clear()
    user_id = callback.from_user.id
    await callback.message.answer(
        "🏠 Bosh menyu. Kerakli bo'limni tanlang:",
        reply_markup=_get_main_menu(user_id)
    )
    await callback.message.delete()
    await callback.answer()

@router.callback_query(F.data == "menu_complex")
async def back_to_menu_complex_callback(callback: CallbackQuery, state: FSMContext):
    if not await check_auth(callback):
        return
    await state.clear()
    user_id = callback.from_user.id
    await callback.message.answer(
        "🏠 Bosh menyu. Kerakli bo'limni tanlang:",
        reply_markup=_get_main_menu(user_id)
    )
    await callback.message.delete()
    await callback.answer()
