from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder
from typing import List, Dict, Any

def get_mode_selection_keyboard() -> InlineKeyboardMarkup:
    """Returns the keyboard to select the bot mode."""
    builder = InlineKeyboardBuilder()
    builder.button(text="⏰ Oddiy rejim (Shaxsiy eslatma)", callback_data="set_mode:simple")
    builder.button(text="🏫 Murakkab rejim (Guruhlarni sozlash)", callback_data="set_mode:complex")
    builder.adjust(1)
    return builder.as_markup()

def get_simple_main_menu(is_owner: bool = False) -> ReplyKeyboardMarkup:
    """Returns the main reply keyboard for Simple Mode."""
    builder = ReplyKeyboardBuilder()
    builder.button(text="➕ Yangi Eslatma")
    builder.button(text="📋 Eslatmalarim")
    builder.button(text="⚙️ Rejimni o'zgartirish")
    if is_owner:
        builder.button(text="👑 Admin Panel")
    builder.adjust(2, 1, 1)
    return builder.as_markup(resize_keyboard=True)

def get_complex_main_menu(is_owner: bool = False) -> ReplyKeyboardMarkup:
    """Returns the main reply keyboard for Complex Mode."""
    builder = ReplyKeyboardBuilder()
    builder.button(text="🏫 Guruhlarim")
    builder.button(text="📚 Vazifa Rejalashtirish")
    builder.button(text="⚙️ Rejimni o'zgartirish")
    if is_owner:
        builder.button(text="👑 Admin Panel")
    builder.adjust(2, 1, 1)
    return builder.as_markup(resize_keyboard=True)

def get_reminders_list_keyboard(reminders: List[Dict[str, Any]]) -> InlineKeyboardMarkup:
    """Returns a list of reminders with option to view/delete."""
    builder = InlineKeyboardBuilder()
    for rem in reminders:
        # e.g., "18:30 - Vazifalarni tekshirish"
        text = f"⏰ {rem['reminder_time']} - {rem['reminder_text'][:20]}"
        builder.button(text=text, callback_data=f"rem:view:{rem['id']}")
    
    builder.button(text="⬅️ Bosh menyu", callback_data="menu_simple")
    builder.adjust(1)
    return builder.as_markup()

def get_reminder_detail_keyboard(reminder_id: int) -> InlineKeyboardMarkup:
    """Keyboard for reminder detail view."""
    builder = InlineKeyboardBuilder()
    builder.button(text="🗑️ O'chirish", callback_data=f"rem:del:{reminder_id}")
    builder.button(text="⬅️ Eslatmalar ro'yxatiga", callback_data="rem_list")
    builder.adjust(1)
    return builder.as_markup()

def get_classes_list_keyboard(classes: List[Dict[str, Any]]) -> InlineKeyboardMarkup:
    """Keyboard for listing all classes."""
    builder = InlineKeyboardBuilder()
    for cls in classes:
        builder.button(text=f"🏫 {cls['class_name']}", callback_data=f"class:view:{cls['id']}")
    
    builder.button(text="➕ Yangi guruh qo'shish", callback_data="class:add")
    builder.button(text="⬅️ Bosh menyu", callback_data="menu_complex")
    builder.adjust(1)
    return builder.as_markup()

def get_class_dashboard_keyboard(class_id: int) -> InlineKeyboardMarkup:
    """Dashboard keyboard for a specific class."""
    builder = InlineKeyboardBuilder()
    builder.button(text="📅 Vazifa Rejalashtirish", callback_data=f"hw:add:{class_id}")
    builder.button(text="📋 Rejalashtirilgan vazifalar", callback_data=f"hw:list:{class_id}")
    builder.button(text="📝 Guruhni tahrirlash", callback_data=f"class:edit:{class_id}")
    builder.button(text="🗑️ Guruhni o'chirish", callback_data=f"class:del:{class_id}")
    builder.button(text="⬅️ Guruhlar ro'yxatiga", callback_data="class_list")
    builder.adjust(2, 2, 1)
    return builder.as_markup()

def get_class_edit_keyboard(class_id: int) -> InlineKeyboardMarkup:
    """Options for editing a class."""
    builder = InlineKeyboardBuilder()
    builder.button(text="✏️ Nomini o'zgartirish", callback_data=f"class:edit_name:{class_id}")
    builder.button(text="🔗 Telegram Guruhni tahrirlash", callback_data=f"class:edit_chat:{class_id}")
    builder.button(text="💬 Topic (Mavzu) ID tahrirlash", callback_data=f"class:edit_topic:{class_id}")
    builder.button(text="⏰ Vazifa yuborish vaqti", callback_data=f"class:edit_stime:{class_id}")
    builder.button(text="⏰ Ustozga eslatma vaqti", callback_data=f"class:edit_rtime:{class_id}")
    builder.button(text="⬅️ Guruh paneliga", callback_data=f"class:view:{class_id}")
    builder.adjust(1)
    return builder.as_markup()

def get_skip_keyboard() -> InlineKeyboardMarkup:
    """Keyboard with skip option."""
    builder = InlineKeyboardBuilder()
    builder.button(text="➡️ O'tkazib yuborish (Topic yo'q)", callback_data="class:skip_topic")
    builder.button(text="❌ Bekor qilish", callback_data="cancel_action")
    builder.adjust(1)
    return builder.as_markup()

def get_confirm_delete_class_keyboard(class_id: int) -> InlineKeyboardMarkup:
    """Confirm deletion keyboard."""
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Ha, o'chirilsin", callback_data=f"class:del_conf:{class_id}")
    builder.button(text="❌ Yo'q, bekor qilish", callback_data=f"class:view:{class_id}")
    builder.adjust(2)
    return builder.as_markup()

def get_homeworks_list_keyboard(homeworks: List[Dict[str, Any]], class_id: int) -> InlineKeyboardMarkup:
    """List of scheduled homework items."""
    builder = InlineKeyboardBuilder()
    for hw in homeworks:
        status = "✅" if hw['is_sent'] else "⏳"
        text = f"{status} {hw['scheduled_date']} - {hw['homework_text'][:20]}..."
        builder.button(text=text, callback_data=f"hw:view:{hw['id']}")
    
    builder.button(text="➕ Vazifa qo'shish", callback_data=f"hw:add:{class_id}")
    builder.button(text="⬅️ Guruh paneliga", callback_data=f"class:view:{class_id}")
    builder.adjust(1)
    return builder.as_markup()

def get_homework_detail_keyboard(homework_id: int, class_id: int) -> InlineKeyboardMarkup:
    """Detail view keyboard for a scheduled homework."""
    builder = InlineKeyboardBuilder()
    builder.button(text="🗑️ O'chirish", callback_data=f"hw:del:{homework_id}")
    builder.button(text="⬅️ Vazifalar ro'yxatiga", callback_data=f"hw:list:{class_id}")
    builder.adjust(1)
    return builder.as_markup()

def get_cancel_keyboard() -> InlineKeyboardMarkup:
    """Generic cancel keyboard for state cancellation."""
    builder = InlineKeyboardBuilder()
    builder.button(text="❌ Bekor qilish", callback_data="cancel_action")
    return builder.as_markup()

# =====================================================================
#                  👑 OWNER / ADMIN PANEL KEYBOARDS
# =====================================================================

def get_owner_panel_keyboard() -> InlineKeyboardMarkup:
    """Owner admin panel keyboard."""
    builder = InlineKeyboardBuilder()
    builder.button(text="👨‍🏫 O'qituvchilar ro'yxati", callback_data="owner:teachers")
    builder.button(text="➕ O'qituvchi qo'shish", callback_data="owner:add_teacher")
    builder.button(text="⬅️ Bosh menyu", callback_data="owner:back_menu")
    builder.adjust(1)
    return builder.as_markup()

def get_teachers_list_keyboard(teachers: List[Dict[str, Any]]) -> InlineKeyboardMarkup:
    """List of teachers with option to view/delete."""
    builder = InlineKeyboardBuilder()
    for t in teachers:
        status = "🟢" if t.get('is_active', 1) else "🔴"
        builder.button(
            text=f"{status} {t['full_name']} (ID: {t['user_id']})",
            callback_data=f"owner:view_t:{t['user_id']}"
        )
    
    builder.button(text="➕ O'qituvchi qo'shish", callback_data="owner:add_teacher")
    builder.button(text="⬅️ Admin panelga", callback_data="owner:panel")
    builder.adjust(1)
    return builder.as_markup()

def get_teacher_detail_keyboard(teacher_user_id: int) -> InlineKeyboardMarkup:
    """Detail view for a specific teacher."""
    builder = InlineKeyboardBuilder()
    builder.button(text="🗑️ O'qituvchini o'chirish", callback_data=f"owner:del_t:{teacher_user_id}")
    builder.button(text="⬅️ O'qituvchilar ro'yxatiga", callback_data="owner:teachers")
    builder.adjust(1)
    return builder.as_markup()

def get_confirm_delete_teacher_keyboard(teacher_user_id: int) -> InlineKeyboardMarkup:
    """Confirm teacher deletion."""
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Ha, o'chirilsin", callback_data=f"owner:del_t_conf:{teacher_user_id}")
    builder.button(text="❌ Yo'q, bekor qilish", callback_data=f"owner:view_t:{teacher_user_id}")
    builder.adjust(2)
    return builder.as_markup()

def get_homework_time_keyboard(default_time: str) -> InlineKeyboardMarkup:
    """Returns selection for homework sending time."""
    builder = InlineKeyboardBuilder()
    builder.button(text=f"⏰ Guruh standart vaqti ({default_time})", callback_data=f"hw:time_def:{default_time}")
    builder.button(text="✍️ Boshqa vaqt yozish", callback_data="hw:time_custom")
    builder.button(text="❌ Bekor qilish", callback_data="cancel_action")
    builder.adjust(1)
    return builder.as_markup()

