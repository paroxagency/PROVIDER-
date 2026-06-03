import json
import os
import asyncio
from datetime import datetime, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    filters,
    ContextTypes,
)

# ==============================
# CONFIGURATION
# ==============================
BOT_TOKEN = "8762656367:AAHDrRRrKSAO9-uX3n7qyf5peVqJzTBDIco"
ADMIN_ID = 8629135228
ADMIN_CHANNEL_ID = -1003976845386

# Main channel link (public)
MAIN_CHANNEL = "https://t.me/+HOLHxCKf2ixkY2I1"

# File to store custom approval message
MESSAGE_FILE = "approval_message.json"

# File to store user list (who started the bot)
USERS_FILE = "users.json"

# File to store user cooldown data
COOLDOWN_FILE = "cooldown.json"

# 📸 START IMAGE
PHOTO_CHANNEL_ID = -1003995638467
PHOTO_MESSAGE_ID = 8

# 📱 QR CODE
QR_CHANNEL_ID = -1003995638467
QR_MESSAGE_ID = 7

# 🎬 DEMO VIDEOS
DEMO_CHANNEL_ID = -1003995638467
DEMO_MESSAGE_IDS = [2, 3, 4, 5, 6]

PRICE = 69

CACHE_FILE = "photo_cache.json"
QR_CACHE_FILE = "qr_cache.json"
cached_photo = None
cached_qr = None

SUPPORT_USERNAME = "@its_love_priya"

# Store data
user_demo_messages = {}
pending_messages = {}
user_list = []
user_locks = {}
broadcast_stats = {}
user_cooldowns = {}  # Store cooldown end time for each user

# Custom approval message storage
custom_approval_message = None

# Store inline message IDs for admin panel
admin_messages = {}

# ==============================
# LOAD/SAVE USER LIST
# ==============================
def load_users():
    global user_list
    if os.path.exists(USERS_FILE):
        try:
            with open(USERS_FILE, "r") as f:
                user_list = json.load(f)
        except:
            user_list = []
    else:
        user_list = []

def save_users():
    with open(USERS_FILE, "w") as f:
        json.dump(user_list, f, indent=4)

def add_user(user_id):
    if user_id not in user_list and user_id != ADMIN_ID:
        user_list.append(user_id)
        save_users()
        print(f"✅ New user added: {user_id} (Total: {len(user_list)})")

def remove_user(user_id):
    if user_id in user_list:
        user_list.remove(user_id)
        save_users()
        print(f"❌ User removed: {user_id} (Total: {len(user_list)})")

# Load users on startup
load_users()

# ==============================
# LOAD/SAVE COOLDOWN DATA
# ==============================
def load_cooldowns():
    global user_cooldowns
    if os.path.exists(COOLDOWN_FILE):
        try:
            with open(COOLDOWN_FILE, "r") as f:
                data = json.load(f)
                # Convert stored timestamps back to datetime objects
                for user_id, timestamp in data.items():
                    user_cooldowns[int(user_id)] = datetime.fromisoformat(timestamp)
        except:
            user_cooldowns = {}
    else:
        user_cooldowns = {}

def save_cooldowns():
    # Convert datetime objects to ISO format strings for JSON
    cooldown_data = {}
    for user_id, end_time in user_cooldowns.items():
        cooldown_data[str(user_id)] = end_time.isoformat()
    with open(COOLDOWN_FILE, "w") as f:
        json.dump(cooldown_data, f, indent=4)

def set_cooldown(user_id, minutes=5):
    """Set cooldown for user"""
    user_cooldowns[user_id] = datetime.now() + timedelta(minutes=minutes)
    save_cooldowns()

def get_cooldown_remaining(user_id):
    """Get remaining cooldown time in seconds"""
    if user_id in user_cooldowns:
        remaining = (user_cooldowns[user_id] - datetime.now()).total_seconds()
        if remaining > 0:
            return int(remaining)
        else:
            # Cooldown expired, remove it
            del user_cooldowns[user_id]
            save_cooldowns()
    return 0

# Load cooldowns on startup
load_cooldowns()

# ==============================
# LOAD/SAVE CUSTOM MESSAGE
# ==============================
def load_custom_message():
    global custom_approval_message
    if os.path.exists(MESSAGE_FILE):
        try:
            with open(MESSAGE_FILE, "r") as f:
                data = json.load(f)
                custom_approval_message = data.get("message")
        except:
            custom_approval_message = None

def save_custom_message():
    with open(MESSAGE_FILE, "w") as f:
        json.dump({"message": custom_approval_message}, f, indent=4)

# Load message on startup
load_custom_message()

# ==============================
# PREVENT FORWARDING
# ==============================
async def prevent_forward(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_message.forward_from:
        await update.effective_message.delete()
        await update.message.reply_text("❌ Forwarding bot messages is not allowed!")
        return True
    return False

# ==============================
# CACHE FUNCTIONS
# ==============================
def load_photo_cache():
    global cached_photo
    if os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, "r") as f:
                data = json.load(f)
                cached_photo = data.get("photo_id")
        except:
            pass

def save_photo_cache(photo_id):
    with open(CACHE_FILE, "w") as f:
        json.dump({"photo_id": photo_id}, f)

def load_qr_cache():
    global cached_qr
    if os.path.exists(QR_CACHE_FILE):
        try:
            with open(QR_CACHE_FILE, "r") as f:
                data = json.load(f)
                cached_qr = data.get("qr_id")
        except:
            pass

def save_qr_cache(qr_id):
    with open(QR_CACHE_FILE, "w") as f:
        json.dump({"qr_id": qr_id}, f)

# ==============================
# GET START IMAGE
# ==============================
async def get_photo_file_id(context):
    global cached_photo
    if cached_photo:
        return cached_photo
    load_photo_cache()
    if cached_photo:
        return cached_photo
    try:
        msg = await context.bot.forward_message(
            chat_id=ADMIN_ID,
            from_chat_id=PHOTO_CHANNEL_ID,
            message_id=PHOTO_MESSAGE_ID,
        )
        if msg.photo:
            cached_photo = msg.photo[-1].file_id
            save_photo_cache(cached_photo)
            await msg.delete()
            return cached_photo
    except Exception as e:
        print(f"Start image error: {e}")
    return None

# ==============================
# GET QR CODE
# ==============================
async def get_qr_file_id(context):
    global cached_qr
    if cached_qr:
        return cached_qr
    load_qr_cache()
    if cached_qr:
        return cached_qr
    try:
        msg = await context.bot.forward_message(
            chat_id=ADMIN_ID,
            from_chat_id=QR_CHANNEL_ID,
            message_id=QR_MESSAGE_ID,
        )
        if msg.photo:
            cached_qr = msg.photo[-1].file_id
            save_qr_cache(cached_qr)
            await msg.delete()
            return cached_qr
    except Exception as e:
        print(f"QR error: {e}")
    return None

# ==============================
# SEND PROTECTED DEMO VIDEO
# ==============================
async def send_protected_demo(context, chat_id, user_id, message_id):
    try:
        msg = await context.bot.copy_message(
            chat_id=chat_id,
            from_chat_id=DEMO_CHANNEL_ID,
            message_id=message_id,
            protect_content=True,
        )
        if user_id not in user_demo_messages:
            user_demo_messages[user_id] = []
        user_demo_messages[user_id].append(msg.message_id)
        return True
    except Exception as e:
        print(f"Demo error for {message_id}: {e}")
        try:
            msg = await context.bot.copy_message(
                chat_id=chat_id,
                from_chat_id=DEMO_CHANNEL_ID,
                message_id=message_id,
            )
            if user_id not in user_demo_messages:
                user_demo_messages[user_id] = []
            user_demo_messages[user_id].append(msg.message_id)
            return True
        except Exception as e2:
            print(f"Demo fallback error: {e2}")
            return False

async def auto_delete_demo_messages(context, chat_id, user_id):
    await asyncio.sleep(30)
    if user_id in user_demo_messages:
        for msg_id in user_demo_messages[user_id]:
            try:
                await context.bot.delete_message(chat_id=chat_id, message_id=msg_id)
            except:
                pass
        user_demo_messages[user_id] = []

# ==============================
# SCREENSHOT ANIMATION
# ==============================
async def screenshot_animation(message):
    frames = [
        "📸 Processing... ▓░░░░░░░░░ 10%",
        "📸 Processing... ▓▓░░░░░░░░ 30%",
        "📸 Processing... ▓▓▓▓░░░░░░ 60%",
        "📸 Processing... ▓▓▓▓▓▓░░░░ 80%",
        "📸 Processing... ▓▓▓▓▓▓▓▓▓▓ 100%",
    ]
    for frame in frames:
        try:
            await message.edit_text(frame)
            await asyncio.sleep(0.3)
        except:
            pass

# ==============================
# USER LOCK MANAGEMENT
# ==============================
def get_user_lock(user_id):
    if user_id not in user_locks:
        user_locks[user_id] = asyncio.Lock()
    return user_locks[user_id]

# ==============================
# FORMAT TIME FUNCTION
# ==============================
def format_time(seconds):
    """Format seconds into MM:SS format"""
    minutes = seconds // 60
    remaining_seconds = seconds % 60
    return f"{minutes}:{remaining_seconds:02d}"

# ==============================
# START COMMAND
# ==============================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await prevent_forward(update, context):
        return
    
    user_id = update.effective_user.id
    
    # Use lock to prevent race conditions
    async with get_user_lock(user_id):
        # Add user to list
        if user_id not in user_list and user_id != ADMIN_ID:
            user_list.append(user_id)
            save_users()
            print(f"✅ New user: {user_id} (Total: {len(user_list)})")
    
    # Load data in parallel
    photo_id = await get_photo_file_id(context)
    
    text = """🔥 Premium Video Pack - Sirf ₹69

✅ One Time Payment 
✅ Lifetime Access
✅ Instant Delivery

💎 What You Get:
• Full HD Quality Videos  
• Regular New Updates  
• 24x7 Support  

Price: ₹69 Only 💰  

👇 Choose an option"""
    
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("💳 BUY NOW - ₹69", callback_data="buy")],
        [InlineKeyboardButton("🎬 DEMO", callback_data="demo")],
        [InlineKeyboardButton("👁️ MAIN CHANNEL", url=MAIN_CHANNEL)]
    ])
    
    if photo_id:
        await update.message.reply_photo(photo_id, caption=text, reply_markup=keyboard)
    else:
        await update.message.reply_text(text, reply_markup=keyboard)

# ==============================
# ADMIN SET COMMAND
# ==============================
async def set_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global custom_approval_message
    
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("❌ Only admin can use this command!")
        return
    
    message_text = update.message.text.replace("/set", "").strip()
    
    if not message_text:
        current_msg = custom_approval_message if custom_approval_message else 'Not set'
        await update.message.reply_text(
            "📝 *How to use /set command:*\n\n"
            "Just type /set followed by your message\n\n"
            "💡 *Tip:* Use \\n for new line\n\n"
            f"📋 *Current message:*\n{current_msg}",
            parse_mode="Markdown"
        )
        return
    
    custom_approval_message = message_text
    save_custom_message()
    load_custom_message()
    
    await update.message.reply_text(
        f"✅ *NEW Approval message saved successfully!*\n\n"
        f"─────────────────────\n"
        f"{custom_approval_message}\n"
        f"─────────────────────\n\n"
        f"⚠️ This is the NEW message that will be sent to approved users.",
        parse_mode="Markdown"
    )

# ==============================
# SHOW CURRENT MESSAGE
# ==============================
async def show_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global custom_approval_message
    
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("❌ Only admin can use this command!")
        return
    
    load_custom_message()
    
    if custom_approval_message:
        await update.message.reply_text(
            f"📋 *Current approval message:*\n\n"
            f"─────────────────────\n"
            f"{custom_approval_message}\n"
            f"─────────────────────\n\n"
            f"💡 Use `/set new message` to change it.",
            parse_mode="Markdown"
        )
    else:
        await update.message.reply_text(
            "❌ *No message set!*\nUse `/set your message` to set one.",
            parse_mode="Markdown"
        )

# ==============================
# BROADCAST COMMAND (FULLY FIXED)
# ==============================
async def broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("❌ Only admin can use this command!")
        return
    
    # Check if replying to a message
    if update.message.reply_to_message:
        replied_msg = update.message.reply_to_message
        
        if not user_list:
            await update.message.reply_text("❌ No users found! No one has started the bot yet.")
            return
        
        status_msg = await update.message.reply_text(
            f"📤 *Broadcast Started!*\n\n"
            f"👥 Total users: `{len(user_list)}`\n"
            f"⏳ Sending messages...",
            parse_mode="Markdown"
        )
        
        success_count = 0
        fail_count = 0
        blocked_users = []
        
        for user_id in user_list:
            try:
                if replied_msg.text:
                    await context.bot.send_message(
                        chat_id=user_id,
                        text=replied_msg.text,
                        parse_mode="Markdown"
                    )
                elif replied_msg.photo:
                    caption = replied_msg.caption if replied_msg.caption else ""
                    await context.bot.send_photo(
                        chat_id=user_id,
                        photo=replied_msg.photo[-1].file_id,
                        caption=caption,
                        parse_mode="Markdown"
                    )
                elif replied_msg.video:
                    caption = replied_msg.caption if replied_msg.caption else ""
                    await context.bot.send_video(
                        chat_id=user_id,
                        video=replied_msg.video.file_id,
                        caption=caption,
                        parse_mode="Markdown"
                    )
                elif replied_msg.document:
                    caption = replied_msg.caption if replied_msg.caption else ""
                    await context.bot.send_document(
                        chat_id=user_id,
                        document=replied_msg.document.file_id,
                        caption=caption,
                        parse_mode="Markdown"
                    )
                success_count += 1
                await asyncio.sleep(0.05)
            except Exception as e:
                print(f"Failed to send to {user_id}: {e}")
                fail_count += 1
                if "blocked" in str(e).lower() or "chat not found" in str(e).lower():
                    blocked_users.append(user_id)
                    remove_user(user_id)
        
        await status_msg.edit_text(
            f"✅ *Broadcast Completed!*\n\n"
            f"👥 Total users: `{len(user_list)}`\n"
            f"✅ Success: `{success_count}`\n"
            f"❌ Failed: `{fail_count}`\n"
            f"🚫 Removed: `{len(blocked_users)}`",
            parse_mode="Markdown"
        )
        return
    
    # For regular text message (not reply)
    message_text = update.message.text.replace("/sendmsg", "").strip()
    
    if not message_text:
        await update.message.reply_text(
            "📝 *How to use /sendmsg:*\n\n"
            "**Option 1 (Text only):**\n"
            "/sendmsg Your message here\n\n"
            "**Option 2 (Reply to any message):**\n"
            "Reply to any message (text, photo, video, document) with /sendmsg\n\n"
            f"👥 *Total users:* `{len(user_list)}`\n\n"
            "⚠️ *Note:* Users must have started the bot to receive messages.",
            parse_mode="Markdown"
        )
        return
    
    if not user_list:
        await update.message.reply_text("❌ No users found! No one has started the bot yet.")
        return
    
    status_msg = await update.message.reply_text(
        f"📤 *Broadcast Started!*\n\n"
        f"👥 Total users: `{len(user_list)}`\n"
        f"⏳ Sending messages...",
        parse_mode="Markdown"
    )
    
    success_count = 0
    fail_count = 0
    blocked_users = []
    
    for user_id in user_list:
        try:
            await context.bot.send_message(
                chat_id=user_id,
                text=message_text,
                parse_mode="Markdown"
            )
            success_count += 1
            await asyncio.sleep(0.05)
        except Exception as e:
            print(f"Failed to send to {user_id}: {e}")
            fail_count += 1
            if "blocked" in str(e).lower() or "chat not found" in str(e).lower():
                blocked_users.append(user_id)
                remove_user(user_id)
    
    await status_msg.edit_text(
        f"✅ *Broadcast Completed!*\n\n"
        f"👥 Total users: `{len(user_list)}`\n"
        f"✅ Success: `{success_count}`\n"
        f"❌ Failed: `{fail_count}`\n"
        f"🚫 Removed: `{len(blocked_users)}`",
        parse_mode="Markdown"
    )

# ==============================
# STATS COMMAND
# ==============================
async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("❌ Only admin can use this command!")
        return
    
    await update.message.reply_text(
        f"📊 *BOT STATISTICS*\n\n"
        f"👥 Total Users: `{len(user_list)}`\n"
        f"💰 Price: ₹{PRICE}\n"
        f"🎬 Demo Videos: {len(DEMO_MESSAGE_IDS)}\n"
        f"✅ Bot Status: Online\n"
        f"🚀 Performance: Optimized\n"
        f"📝 Message Status: {'Set' if custom_approval_message else 'Not Set'}",
        parse_mode="Markdown"
    )

# ==============================
# BUY CALLBACK
# ==============================
async def buy_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    qr_id = await get_qr_file_id(context)
    
    text = f"""💎 Premium Video Pack

Amount: ₹{PRICE}
Plan: Lifetime Access ✅

Steps:
1️⃣ Scan QR code below
2️⃣ Pay ₹{PRICE}
3️⃣ Send screenshot

⚠️ Note: Only ₹{PRICE} allowed

👇 After payment"""
    
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ I HAVE PAID", callback_data="paid")]
    ])
    
    if qr_id:
        await query.message.reply_photo(photo=qr_id, caption=text, reply_markup=keyboard)
    else:
        await query.message.reply_text(text, reply_markup=keyboard)
    
    await query.message.delete()

# ==============================
# DEMO CALLBACK
# ==============================
async def demo_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    chat_id = query.message.chat.id
    
    loading_msg = await query.message.reply_text("🎬 Loading demo videos...")
    
    for msg_id in DEMO_MESSAGE_IDS:
        await send_protected_demo(context, chat_id, user_id, msg_id)
        await asyncio.sleep(0.3)
    
    await loading_msg.delete()
    asyncio.create_task(auto_delete_demo_messages(context, chat_id, user_id))
    
    last_text = """─────────────────────
🎬 Demo videos shown above! 🎬
─────────────────────

⏰ Videos will auto-delete in 30 seconds
🔒 Videos cannot be saved or forwarded

👇 Get full access now 👇"""
    
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("💳 BUY NOW - ₹69", callback_data="buy")],
        [InlineKeyboardButton("👁️ MAIN CHANNEL", url=MAIN_CHANNEL)]
    ])
    
    await query.message.reply_text(last_text, reply_markup=keyboard)
    await query.message.delete()

# ==============================
# PAID BUTTON
# ==============================
async def paid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if context.user_data is None:
        context.user_data = {}
    context.user_data["waiting"] = True
    await query.message.reply_text("📸 Send payment screenshot now")

# ==============================
# SCREENSHOT HANDLER WITH COOLDOWN
# ==============================
async def screenshot(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await prevent_forward(update, context):
        return
    
    user = update.effective_user
    user_id = user.id
    chat_id = update.effective_chat.id
    
    # Check cooldown
    remaining_seconds = get_cooldown_remaining(user_id)
    if remaining_seconds > 0:
        # User is in cooldown
        time_str = format_time(remaining_seconds)
        await update.message.reply_text(
            f"⏳ *You have already uploaded a screenshot!*\n\n"
            f"Please wait `{time_str}` minutes before sending another screenshot.\n\n"
            f"⏰ *Remaining time:* {time_str}\n\n"
            f"💡 *Tip:* Admin will review your payment shortly.",
            parse_mode="Markdown"
        )
        return
    
    processing_msg = await update.message.reply_text("📸 Processing...")
    await screenshot_animation(processing_msg)
    
    photo = update.message.photo[-1]
    photo_file_id = photo.file_id
    
    received_text = """─────────────────────
✅ SCREENSHOT RECEIVED! ✅
─────────────────────

📌 Admin will verify your payment
⏳ This takes 2-5 minutes

⚠️ Don't send fake payment!

⏰ *You can send next screenshot after 5 minutes*

─────────────────────"""
    
    user_msg = await update.message.reply_text(received_text, parse_mode="Markdown")
    pending_messages[user_id] = {
        "chat_id": chat_id,
        "message_id": user_msg.message_id
    }
    
    # Set cooldown for 5 minutes
    set_cooldown(user_id, minutes=5)
    
    await processing_msg.delete()
    
    caption = f"""
📥 PAYMENT RECEIVED
─────────────────────
🆔 ID: {user.id}
👤 @{user.username or 'no username'}
📛 {user.first_name or ''}
⏰ {datetime.now().strftime('%H:%M:%S')}
─────────────────────
"""
    
    admin_keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ APPROVED", callback_data=f"approve_{user_id}"),
         InlineKeyboardButton("❌ DISMISS", callback_data=f"dismiss_{user_id}")],
        [InlineKeyboardButton("💬 DIRECT CHAT", callback_data=f"chat_{user_id}")]
    ])
    
    try:
        sent_msg = await context.bot.send_photo(
            chat_id=ADMIN_CHANNEL_ID,
            photo=photo_file_id,
            caption=caption,
            reply_markup=admin_keyboard,
        )
        admin_messages[user_id] = sent_msg.message_id
    except Exception as e:
        await update.message.reply_text(f"❌ Failed: {e}")
    
    if context.user_data:
        context.user_data["waiting"] = False

# ==============================
# APPROVE CALLBACK
# ==============================
async def approve_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global custom_approval_message
    
    query = update.callback_query
    await query.answer()
    
    if query.from_user.id != ADMIN_ID:
        await query.message.reply_text("❌ Unauthorized")
        return
    
    user_id = int(query.data.split("_")[1])
    
    load_custom_message()
    
    if not custom_approval_message:
        await query.message.reply_text("❌ No approval message set! Use /set command first.")
        return
    
    try:
        await context.bot.send_message(
            chat_id=user_id,
            text=custom_approval_message
        )
        
        if user_id in pending_messages:
            msg_data = pending_messages[user_id]
            try:
                await context.bot.edit_message_text(
                    chat_id=msg_data["chat_id"],
                    message_id=msg_data["message_id"],
                    text="✅ Payment Verified! Access sent to your DM."
                )
                del pending_messages[user_id]
            except:
                pass
        
        new_keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("💬 DIRECT CHAT", callback_data=f"chat_{user_id}")]
        ])
        
        try:
            await query.message.edit_reply_markup(reply_markup=new_keyboard)
        except:
            pass
        
        if user_id in admin_messages:
            try:
                await context.bot.edit_message_reply_markup(
                    chat_id=ADMIN_CHANNEL_ID,
                    message_id=admin_messages[user_id],
                    reply_markup=new_keyboard
                )
            except:
                pass
        
        await query.message.reply_text(f"✅ User {user_id} approved! Direct chat button remains.")
        
    except Exception as e:
        await query.message.reply_text(f"❌ Error: {e}")

# ==============================
# DISMISS CALLBACK
# ==============================
async def dismiss_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if query.from_user.id != ADMIN_ID:
        await query.message.reply_text("❌ Unauthorized")
        return
    
    user_id = int(query.data.split("_")[1])
    
    try:
        await context.bot.send_message(
            user_id,
            """─────────────────────
❌ PAYMENT DECLINED ❌
─────────────────────

Your payment could not be verified.

📞 Contact support: @its_love_priya
─────────────────────"""
        )
        
        if user_id in pending_messages:
            msg_data = pending_messages[user_id]
            try:
                await context.bot.delete_message(
                    chat_id=msg_data["chat_id"],
                    message_id=msg_data["message_id"]
                )
                del pending_messages[user_id]
            except:
                pass
        
        try:
            await query.message.edit_reply_markup(reply_markup=None)
        except:
            pass
        
        if user_id in admin_messages:
            try:
                await context.bot.edit_message_reply_markup(
                    chat_id=ADMIN_CHANNEL_ID,
                    message_id=admin_messages[user_id],
                    reply_markup=None
                )
            except:
                pass
        
        await query.message.reply_text(f"❌ User {user_id} dismissed. All buttons removed.")
        
    except Exception as e:
        await query.message.reply_text(f"❌ Error: {e}")

# ==============================
# DIRECT CHAT CALLBACK
# ==============================
async def chat_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if query.from_user.id != ADMIN_ID:
        await query.message.reply_text("❌ Unauthorized")
        return
    
    user_id = int(query.data.split("_")[1])
    
    chat_link = f"tg://user?id={user_id}"
    
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("💬 OPEN CHAT", url=chat_link)]
    ])
    
    await query.message.reply_text(
        f"📞 *Direct Chat with User*\n\nUser ID: `{user_id}`\n\nClick below to start chat:",
        reply_markup=keyboard,
        parse_mode="Markdown"
    )

# ==============================
# COMMANDS
# ==============================
async def buy_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await prevent_forward(update, context):
        return
    qr_id = await get_qr_file_id(context)
    text = f"💎 Premium Video Pack\n\nAmount: ₹{PRICE}\nPlan: Lifetime Access ✅\n\nSend screenshot after payment"
    keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("✅ I HAVE PAID", callback_data="paid")]])
    if qr_id:
        await update.message.reply_photo(photo=qr_id, caption=text, reply_markup=keyboard)
    else:
        await update.message.reply_text(text, reply_markup=keyboard)

async def demo_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await prevent_forward(update, context):
        return
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id
    loading_msg = await update.message.reply_text("🎬 Loading demo videos...")
    for msg_id in DEMO_MESSAGE_IDS:
        await send_protected_demo(context, chat_id, user_id, msg_id)
        await asyncio.sleep(0.3)
    await loading_msg.delete()
    asyncio.create_task(auto_delete_demo_messages(context, chat_id, user_id))
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("💳 BUY NOW - ₹69", callback_data="buy")],
        [InlineKeyboardButton("👁️ MAIN CHANNEL", url=MAIN_CHANNEL)]
    ])
    await update.message.reply_text("🎬 Demo videos above! Auto-delete in 30 sec.\n🔒 Cannot save or forward\n\n👇 Get full access", reply_markup=keyboard)

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await prevent_forward(update, context):
        return
    await update.message.reply_text(
        "🤖 *AVAILABLE COMMANDS*\n\n"
        "👤 *User Commands:*\n"
        "/start - Start the bot\n"
        "/buy - Buy premium videos\n"
        "/demo - Watch demo videos\n"
        "/help - Show this menu\n\n"
        "👑 *Admin Commands:*\n"
        "/set <message> - Set approval message\n"
        "/show - Show current message\n"
        "/sendmsg <message> - Send broadcast (text only)\n"
        "/sendmsg (reply to any message) - Send media broadcast\n"
        "/stats - Show bot statistics\n\n"
        f"💬 *Support:* {SUPPORT_USERNAME}",
        parse_mode="Markdown"
    )

# ==============================
# ERROR HANDLER
# ==============================
async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    print(f"Error: {context.error}")

# ==============================
# MAIN
# ==============================
def main():
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("buy", buy_command))
    app.add_handler(CommandHandler("demo", demo_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("set", set_message))
    app.add_handler(CommandHandler("show", show_message))
    app.add_handler(CommandHandler("sendmsg", broadcast))
    app.add_handler(CommandHandler("stats", stats))
    
    app.add_handler(CallbackQueryHandler(buy_callback, pattern="^buy$"))
    app.add_handler(CallbackQueryHandler(demo_callback, pattern="^demo$"))
    app.add_handler(CallbackQueryHandler(paid, pattern="^paid$"))
    app.add_handler(CallbackQueryHandler(approve_callback, pattern="^approve_"))
    app.add_handler(CallbackQueryHandler(dismiss_callback, pattern="^dismiss_"))
    app.add_handler(CallbackQueryHandler(chat_callback, pattern="^chat_"))
    
    app.add_handler(MessageHandler(filters.PHOTO, screenshot))
    app.add_error_handler(error_handler)
    
    print("=" * 50)
    print("🤖 PREMIUM VIDEO BOT RUNNING...")
    print("=" * 50)
    print(f"✅ Bot Token Set")
    print(f"✅ Admin ID: {ADMIN_ID}")
    print(f"👥 Total Users: {len(user_list)}")
    print(f"📝 Message Status: {'Set' if custom_approval_message else 'Not Set'}")
    print(f"⏰ Cooldown: 5 minutes enabled")
    print("=" * 50)
    app.run_polling()

if __name__ == "__main__":
    main()
