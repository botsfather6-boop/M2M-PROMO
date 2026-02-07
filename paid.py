import asyncio
import logging
import os
import json
import time
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes
from telethon import TelegramClient, functions
from telethon.errors import (
    SessionPasswordNeededError, PhoneCodeInvalidError, PhoneNumberInvalidError, 
    FloodWaitError, PasswordHashInvalidError,
    ApiIdInvalidError, PhoneCodeExpiredError
)
from telethon.tl.functions.channels import JoinChannelRequest, LeaveChannelRequest, GetFullChannelRequest
from telethon.tl.functions.messages import ImportChatInviteRequest, GetFullChatRequest
from telethon.tl.functions.phone import JoinGroupCallRequest, LeaveGroupCallRequest
from telethon.tl.types import DataJSON

# ========================
# CONFIGURATION - YAHAN APNA DATA DALEN
# ========================
BOT_TOKEN = "8292498684:AAHCjJxLNn16PTyPcWeaXMkYWWMecg_zuG0"
API_ID = 38524920  # YOUR_API_ID
API_HASH = "08290d2c8cbd436f3b1c16f082777620"

# ========================
# GLOBAL VARIABLES
# ========================
ACTIVE_CLIENTS = {}
ONLINE_STATUS = {}
KEEP_ALIVE_TASKS = {}

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ========================
# UTILITY FUNCTIONS
# ========================

def load_user_accounts(user_id):
    try:
        if os.path.exists('accounts.json'):
            with open('accounts.json', 'r') as f:
                all_accounts = json.load(f)
                return all_accounts.get(str(user_id), [])
    except:
        pass
    return []

def save_user_accounts(user_id, accounts_list):
    try:
        all_accounts = {}
        if os.path.exists('accounts.json'):
            try:
                with open('accounts.json', 'r') as f:
                    all_accounts = json.load(f)
            except:
                all_accounts = {}
        
        all_accounts[str(user_id)] = accounts_list
        
        with open('accounts.json', 'w') as f:
            json.dump(all_accounts, f, indent=2)
    except Exception as e:
        logger.error(f"Save error: {e}")

async def get_client_for_account(account_data, user_id=None):
    try:
        phone = account_data['phone']
        
        if phone in ACTIVE_CLIENTS:
            client = ACTIVE_CLIENTS[phone]
            if client.is_connected():
                return client
            else:
                await client.connect()
                return client
        
        session_name = account_data['session']
        client = TelegramClient(session_name, API_ID, API_HASH)
        await client.connect()
        
        if await client.is_user_authorized():
            ACTIVE_CLIENTS[phone] = client
            ONLINE_STATUS[phone] = True
            return client
        else:
            await client.disconnect()
            return None
    except Exception as e:
        logger.error(f"Client error: {e}")
        return None

async def keep_account_online(account_data, user_id):
    phone = account_data['phone']
    
    while True:
        try:
            if phone not in ACTIVE_CLIENTS:
                client = await get_client_for_account(account_data, user_id)
                if client:
                    ACTIVE_CLIENTS[phone] = client
                    ONLINE_STATUS[phone] = True
                else:
                    ONLINE_STATUS[phone] = False
                    break
            
            client = ACTIVE_CLIENTS[phone]
            
            if not client.is_connected():
                await client.connect()
            
            try:
                await client(functions.account.UpdateStatusRequest(offline=False))
                await client.send_message('me', '')
                ONLINE_STATUS[phone] = True
                
                user_accs = load_user_accounts(user_id)
                for acc in user_accs:
                    if acc['phone'] == phone:
                        acc['last_active'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                        save_user_accounts(user_id, user_accs)
                        break
                        
            except:
                ONLINE_STATUS[phone] = False
            
            await asyncio.sleep(180)
            
        except asyncio.CancelledError:
            break
        except:
            ONLINE_STATUS[phone] = False
            await asyncio.sleep(60)

async def start_keep_alive(account_data, user_id):
    phone = account_data['phone']
    
    if phone in KEEP_ALIVE_TASKS:
        try:
            KEEP_ALIVE_TASKS[phone].cancel()
        except:
            pass
    
    task = asyncio.create_task(keep_account_online(account_data, user_id))
    KEEP_ALIVE_TASKS[phone] = task
    return task

async def stop_keep_alive(phone):
    if phone in KEEP_ALIVE_TASKS:
        try:
            KEEP_ALIVE_TASKS[phone].cancel()
        except:
            pass
        del KEEP_ALIVE_TASKS[phone]
    
    if phone in ACTIVE_CLIENTS:
        client = ACTIVE_CLIENTS[phone]
        try:
            await client.disconnect()
        except:
            pass
        del ACTIVE_CLIENTS[phone]
    
    if phone in ONLINE_STATUS:
        del ONLINE_STATUS[phone]

# ========================
# COMMAND HANDLERS
# ========================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    keyboard = [
        [InlineKeyboardButton("🚀 Growth Menu", callback_data="growth")],
        [InlineKeyboardButton("➕ Add Account", callback_data="add_account")],
        [InlineKeyboardButton("📋 My Accounts", callback_data="manage_account")],
        [InlineKeyboardButton("❓ Help", callback_data="help")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    text = """🎉 Welcome to Growth Bot! 🎉

🤖 **Bot Features:**
✓ Direct Access - No Requirements
✓ Fast & Smooth Experience
✓ All Features Available

👇 **Select an option:**"""
    
    await update.message.reply_text(text, reply_markup=reply_markup)

async def show_main_menu(user_id, update, context):
    user_accs = load_user_accounts(user_id)
    acc_count = len(user_accs)
    
    online_count = 0
    for acc in user_accs:
        if ONLINE_STATUS.get(acc['phone'], False):
            online_count += 1
    
    keyboard = [
        [InlineKeyboardButton("🚀 Growth Menu", callback_data="growth")],
        [InlineKeyboardButton("➕ Add Account", callback_data="add_account")],
        [InlineKeyboardButton("📋 My Accounts", callback_data="manage_account")],
        [InlineKeyboardButton("❓ Help", callback_data="help")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    text = f"""🎉 Welcome Back! 🎉

📊 **Your Stats:**
👥 Accounts: {acc_count}
🟢 Online: {online_count}
🔴 Offline: {acc_count - online_count if acc_count > 0 else 0}

👇 **Select an option:**"""
    
    if hasattr(update, 'callback_query'):
        await update.callback_query.edit_message_text(text, reply_markup=reply_markup)
    else:
        await update.message.reply_text(text, reply_markup=reply_markup)

# ========================
# BUTTON HANDLERS
# ========================

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    data = query.data

    if data == "growth":
        user_accs = load_user_accounts(user_id)
        if not user_accs:
            keyboard = [[InlineKeyboardButton("➕ Add Account First", callback_data="add_account")]]
            await query.edit_message_text(
                "⚠️ No accounts found!\nAdd account first:",
                reply_markup=InlineKeyboardMarkup(keyboard)
            )
            return
        
        online_count = sum(1 for acc in user_accs if ONLINE_STATUS.get(acc['phone'], False))
        
        keyboard = [
            [InlineKeyboardButton("📢 Channel Join", callback_data="channel_join")],
            [InlineKeyboardButton("🎙️ VC Join", callback_data="vc_join")],
            [InlineKeyboardButton("❌ Channel Leave", callback_data="channel_leave")],
            [InlineKeyboardButton("🚪 Logout Account", callback_data="logout_menu")],
            [InlineKeyboardButton("🔙 Main Menu", callback_data="main_menu")]
        ]
        
        await query.edit_message_text(
            f"🚀 **Growth Menu**\n\n"
            f"👥 Accounts: {len(user_accs)}\n"
            f"🟢 Online: {online_count}\n\n"
            f"👇 **Choose option:**",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

    elif data == "channel_join":
        user_accs = load_user_accounts(user_id)
        if not user_accs:
            await query.answer("No accounts!", show_alert=True)
            return
        
        await query.edit_message_text(
            "📢 **Channel Join**\n\n"
            "Send channel link:\n"
            "• @channelname\n"
            "• t.me/channel\n"
            "• t.me/+invitehash\n\n"
            "Bot will join with all accounts."
        )
        context.user_data['waiting_for_channel'] = True

    elif data == "vc_join":
        user_accs = load_user_accounts(user_id)
        if not user_accs:
            await query.answer("No accounts!", show_alert=True)
            return
        
        await query.edit_message_text(
            "🎙️ **Voice Chat Join**\n\n"
            "Send VC link:\n"
            "• t.me/channel?voicechat\n"
            "• t.me/channel?videochat\n"
            "• t.me/c/chatid?voicechat\n\n"
            "Make sure VC is active!"
        )
        context.user_data['waiting_for_vc'] = True

    elif data == "channel_leave":
        keyboard = [
            [InlineKeyboardButton("✅ YES", callback_data="leave_confirm")],
            [InlineKeyboardButton("❌ NO", callback_data="growth")]
        ]
        await query.edit_message_text(
            "⚠️ Leave ALL channels from ALL accounts?\n\n"
            "Are you sure?",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

    elif data == "leave_confirm":
        await query.edit_message_text("⏳ Leaving channels...")
        
        user_accs = load_user_accounts(user_id)
        total_left = 0
        
        for acc in user_accs:
            try:
                client = await get_client_for_account(acc, user_id)
                if client:
                    async for dialog in client.iter_dialogs():
                        if dialog.is_channel:
                            try:
                                await client(LeaveChannelRequest(dialog.entity))
                                total_left += 1
                                await asyncio.sleep(1)
                            except:
                                pass
            except:
                pass
        
        await query.edit_message_text(f"✅ Left {total_left} channels")

    elif data == "logout_menu":
        user_accs = load_user_accounts(user_id)
        if not user_accs:
            await query.answer("No accounts!", show_alert=True)
            return
        
        keyboard = []
        for acc in user_accs:
            online = "🟢" if ONLINE_STATUS.get(acc['phone'], False) else "🔴"
            btn_text = f"{online} {acc.get('username', 'No @')}"
            keyboard.append([InlineKeyboardButton(btn_text, callback_data=f"logout_{acc['phone']}")])
        
        keyboard.append([InlineKeyboardButton("🔙 Back", callback_data="growth")])
        
        await query.edit_message_text(
            "🚪 **Logout Account**\n\n"
            "Select account to logout:",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

    elif data.startswith("logout_"):
        phone = data.split("logout_")[1]
        user_accs = load_user_accounts(user_id)
        
        await stop_keep_alive(phone)
        
        new_accs = []
        logged_acc = None
        for acc in user_accs:
            if acc['phone'] == phone:
                logged_acc = acc
            else:
                new_accs.append(acc)
        
        save_user_accounts(user_id, new_accs)
        
        if logged_acc and 'session' in logged_acc:
            try:
                os.remove(f"{logged_acc['session']}.session")
            except:
                pass
        
        await query.edit_message_text(
            f"✅ Account logged out!\n"
            f"📱 {phone}\n"
            f"👤 {logged_acc.get('username', 'Unknown')}\n\n"
            f"Remaining: {len(new_accs)} accounts"
        )

    elif data == "add_account":
        await query.edit_message_text(
            "➕ **Add Account**\n\n"
            "Send phone number with country code:\n"
            "Example: +919876543210\n\n"
            "Account will be saved permanently!"
        )
        context.user_data['waiting_for_phone'] = True

    elif data == "manage_account":
        user_accs = load_user_accounts(user_id)
        if not user_accs:
            await query.answer("No accounts!", show_alert=True)
            return
        
        text = "📋 **My Accounts**\n\n"
        for i, acc in enumerate(user_accs, 1):
            online = "🟢" if ONLINE_STATUS.get(acc['phone'], False) else "🔴"
            text += f"{i}. {online} {acc.get('username', 'No @')}\n"
            text += f"   📱 {acc['phone']}\n"
            text += f"   🕐 {acc.get('last_active', 'Never')}\n\n"
        
        online_count = sum(1 for acc in user_accs if ONLINE_STATUS.get(acc['phone'], False))
        text += f"🟢 Online: {online_count} | 🔴 Offline: {len(user_accs)-online_count}"
        
        keyboard = [
            [InlineKeyboardButton("🔄 Refresh", callback_data="manage_account")],
            [InlineKeyboardButton("➕ Add More", callback_data="add_account")],
            [InlineKeyboardButton("🔙 Main Menu", callback_data="main_menu")]
        ]
        
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

    elif data == "help":
        await query.edit_message_text(
            "❓ **Help**\n\n"
            "🚀 **Features:**\n"
            "• Add unlimited accounts\n"
            "• Join channels\n"
            "• Join voice chats\n"
            "• 24/7 online status\n"
            "• Permanent storage\n\n"
            "📞 **Support:** @hotbanner"
        )

    elif data == "contact_owner":
        await query.message.reply_text("📞 Owner: @hotbanner")

    elif data == "main_menu":
        await show_main_menu(user_id, update, context)

# ========================
# MESSAGE HANDLER
# ========================

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    text = update.message.text.strip()

    # PHONE NUMBER INPUT
    if context.user_data.get('waiting_for_phone'):
        phone = text
        
        if not phone.startswith('+'):
            await update.message.reply_text("❌ Send with country code: +919876543210")
            return
        
        # Check duplicate
        user_accs = load_user_accounts(user_id)
        for acc in user_accs:
            if acc['phone'] == phone:
                await update.message.reply_text(f"❌ Already added!\nUse logout to remove.")
                context.user_data.pop('waiting_for_phone', None)
                return
        
        await update.message.reply_text(f"🔍 Processing: {phone}\n⏳ Sending OTP...")
        
        try:
            timestamp = int(time.time())
            session_name = f"sessions/sess_{user_id}_{timestamp}"
            os.makedirs("sessions", exist_ok=True)
            
            client = TelegramClient(session_name, API_ID, API_HASH)
            await client.connect()
            
            sent = await client.send_code_request(phone)
            
            await update.message.reply_text(
                f"✅ OTP Sent!\n"
                f"📱 {phone}\n\n"
                f"Send 5-digit OTP code:"
            )
            
            context.user_data.update({
                'phone': phone,
                'client': client,
                'session': session_name,
                'step': 'code',
                'phone_code_hash': sent.phone_code_hash,
                'otp_time': time.time()
            })
            context.user_data.pop('waiting_for_phone', None)
            
        except Exception as e:
            await update.message.reply_text(f"❌ Error: {str(e)[:100]}")
            context.user_data.clear()
        return

    # OTP CODE
    if context.user_data.get('step') == 'code':
        code = text
        
        if not code.isdigit() or len(code) != 5:
            await update.message.reply_text("❌ 5-digit OTP required!")
            return
        
        client = context.user_data.get('client')
        phone = context.user_data.get('phone')
        
        if not client:
            await update.message.reply_text("❌ Session expired!")
            context.user_data.clear()
            return
        
        await update.message.reply_text("⏳ Verifying OTP...")
        
        try:
            await client.sign_in(
                phone=phone,
                code=code,
                phone_code_hash=context.user_data['phone_code_hash']
            )
            
            me = await client.get_me()
            
            account = {
                'phone': phone,
                'session': context.user_data['session'],
                'username': me.username or 'No username',
                'user_id': me.id,
                'added_date': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                'last_active': datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
            
            user_accs = load_user_accounts(user_id)
            user_accs.append(account)
            save_user_accounts(user_id, user_accs)
            
            ACTIVE_CLIENTS[phone] = client
            ONLINE_STATUS[phone] = True
            await start_keep_alive(account, user_id)
            
            context.user_data.clear()
            
            await update.message.reply_text(
                f"✅ Account Added!\n\n"
                f"👤 @{account['username']}\n"
                f"📱 {phone}\n"
                f"📅 {account['added_date']}\n"
                f"🟢 Status: ONLINE\n\n"
                f"Total accounts: {len(user_accs)}"
            )
            
        except SessionPasswordNeededError:
            context.user_data['step'] = '2fa'
            await update.message.reply_text("🔐 2FA required!\nSend 2FA password:")
            
        except Exception as e:
            await update.message.reply_text(f"❌ Error: {str(e)[:100]}")
            context.user_data.clear()
        return

    # 2FA PASSWORD
    if context.user_data.get('step') == '2fa':
        password = text
        client = context.user_data.get('client')
        
        try:
            await client.sign_in(password=password)
            
            me = await client.get_me()
            
            account = {
                'phone': context.user_data['phone'],
                'session': context.user_data['session'],
                'username': me.username or 'No username',
                'user_id': me.id,
                'has_2fa': True,
                'added_date': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                'last_active': datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
            
            user_accs = load_user_accounts(user_id)
            user_accs.append(account)
            save_user_accounts(user_id, user_accs)
            
            ACTIVE_CLIENTS[account['phone']] = client
            ONLINE_STATUS[account['phone']] = True
            await start_keep_alive(account, user_id)
            
            context.user_data.clear()
            
            await update.message.reply_text(
                f"✅ 2FA Account Added!\n\n"
                f"👤 @{account['username']}\n"
                f"📱 {account['phone']}\n"
                f"🔐 2FA: Enabled\n"
                f"🟢 Status: ONLINE"
            )
            
        except Exception as e:
            await update.message.reply_text(f"❌ Error: {str(e)[:100]}")
            context.user_data.clear()
        return

    # CHANNEL JOIN
    if context.user_data.get('waiting_for_channel'):
        channel = text
        user_accs = load_user_accounts(user_id)
        
        if not user_accs:
            await update.message.reply_text("❌ No accounts!")
            context.user_data.pop('waiting_for_channel', None)
            return
        
        msg = await update.message.reply_text(f"⏳ Processing {len(user_accs)} accounts...")
        
        results = {'joined': 0, 'requests': 0, 'already': 0, 'failed': 0}
        
        for idx, acc in enumerate(user_accs, 1):
            try:
                client = await get_client_for_account(acc, user_id)
                if client:
                    try:
                        entity = await client.get_entity(channel)
                        try:
                            await client.get_participants(entity, limit=1)
                            results['already'] += 1
                        except:
                            try:
                                await client(JoinChannelRequest(entity))
                                results['joined'] += 1
                            except Exception as e:
                                if "private" in str(e).lower() or "request" in str(e).lower():
                                    results['requests'] += 1
                                else:
                                    results['failed'] += 1
                    except:
                        if "t.me/+" in channel:
                            try:
                                hash_part = channel.split("t.me/+")[1]
                                await client(ImportChatInviteRequest(hash_part))
                                results['joined'] += 1
                            except Exception as e:
                                if "request" in str(e).lower():
                                    results['requests'] += 1
                                else:
                                    results['failed'] += 1
                        else:
                            results['failed'] += 1
                else:
                    results['failed'] += 1
                
                await asyncio.sleep(1)
                
                if idx % 5 == 0:
                    await msg.edit_text(
                        f"⏳ {idx}/{len(user_accs)}\n"
                        f"✅ {results['joined']} 📨 {results['requests']}\n"
                        f"⚠️ {results['already']} ❌ {results['failed']}"
                    )
                    
            except:
                results['failed'] += 1
        
        await msg.edit_text(
            f"✅ Channel Join Complete!\n\n"
            f"📢 {channel}\n"
            f"👥 Accounts: {len(user_accs)}\n\n"
            f"✅ Joined: {results['joined']}\n"
            f"📨 Requests: {results['requests']}\n"
            f"⚠️ Already: {results['already']}\n"
            f"❌ Failed: {results['failed']}"
        )
        
        context.user_data.pop('waiting_for_channel', None)
        return

    # VC JOIN
    if context.user_data.get('waiting_for_vc'):
        vc_link = text
        user_accs = load_user_accounts(user_id)
        
        if not user_accs:
            await update.message.reply_text("❌ No accounts!")
            context.user_data.pop('waiting_for_vc', None)
            return
        
        msg = await update.message.reply_text(f"🎙️ Starting VC join...")
        
        joined = 0
        already = 0
        failed = 0
        
        for idx, acc in enumerate(user_accs, 1):
            try:
                client = await get_client_for_account(acc, user_id)
                if not client:
                    failed += 1
                    continue
                
                try:
                    if "t.me/c/" in vc_link:
                        # Private group
                        parts = vc_link.split("t.me/c/")[1]
                        chat_id_str = parts.split("?")[0]
                        chat_id = int("-100" + chat_id_str) if not chat_id_str.startswith('-100') else int(chat_id_str)
                        
                        chat = await client.get_entity(chat_id)
                        full_chat = await client(GetFullChatRequest(chat_id=chat.id))
                        
                        if hasattr(full_chat.full_chat, 'call') and full_chat.full_chat.call:
                            call = full_chat.full_chat.call
                            join_as = await client.get_input_entity(acc['user_id'])
                            
                            try:
                                await client(JoinGroupCallRequest(
                                    call=call,
                                    muted=True,
                                    video_stopped=True,
                                    join_as=join_as,
                                    params=DataJSON(data='{}')
                                ))
                                joined += 1
                                await asyncio.sleep(3)
                                
                                try:
                                    await client(LeaveGroupCallRequest(call=call, source=0))
                                except:
                                    pass
                                    
                            except Exception as e:
                                if "already" in str(e).lower():
                                    already += 1
                                else:
                                    failed += 1
                        else:
                            failed += 1
                            
                    else:
                        # Public channel
                        if "https://t.me/" in vc_link:
                            channel_part = vc_link.split("https://t.me/")[1]
                        else:
                            channel_part = vc_link.split("t.me/")[1]
                        
                        channel_username = channel_part.split("?")[0].rstrip('/')
                        
                        try:
                            entity = await client.get_entity(f"@{channel_username}")
                        except:
                            try:
                                entity = await client.get_entity(channel_username)
                            except:
                                entity = await client.get_entity(f"https://t.me/{channel_username}")
                        
                        # Join channel if not member
                        try:
                            await client.get_participants(entity, limit=1)
                        except:
                            try:
                                await client(JoinChannelRequest(entity))
                                await asyncio.sleep(2)
                            except:
                                pass
                        
                        full_chat = await client(GetFullChannelRequest(channel=entity))
                        
                        if hasattr(full_chat.full_chat, 'call') and full_chat.full_chat.call:
                            call = full_chat.full_chat.call
                            join_as = await client.get_input_entity(acc['user_id'])
                            
                            try:
                                await client(JoinGroupCallRequest(
                                    call=call,
                                    muted=True,
                                    video_stopped=True,
                                    join_as=join_as,
                                    params=DataJSON(data='{}')
                                ))
                                joined += 1
                                await asyncio.sleep(3)
                                
                                try:
                                    await client(LeaveGroupCallRequest(call=call, source=0))
                                except:
                                    pass
                                    
                            except Exception as e:
                                if "already" in str(e).lower():
                                    already += 1
                                else:
                                    failed += 1
                        else:
                            failed += 1
                            
                except Exception as e:
                    failed += 1
                
                if idx % 3 == 0:
                    await msg.edit_text(f"⏳ {idx}/{len(user_accs)}\n✅ {joined} ⚠️ {already} ❌ {failed}")
                
                await asyncio.sleep(2)
                
            except:
                failed += 1
        
        success_rate = (joined / len(user_accs)) * 100 if user_accs else 0
        
        await msg.edit_text(
            f"✅ VC Join Complete!\n\n"
            f"🔗 {vc_link[:50]}...\n"
            f"👥 Accounts: {len(user_accs)}\n"
            f"📊 Success: {success_rate:.1f}%\n\n"
            f"✅ Joined: {joined}\n"
            f"⚠️ Already: {already}\n"
            f"❌ Failed: {failed}"
        )
        
        context.user_data.pop('waiting_for_vc', None)
        return

# ========================
# STARTUP
# ========================

async def reconnect_accounts():
    try:
        if not os.path.exists('accounts.json'):
            return
        
        with open('accounts.json', 'r') as f:
            all_accounts = json.load(f)
        
        for user_id_str, accounts in all_accounts.items():
            user_id = int(user_id_str)
            for acc in accounts:
                try:
                    session_file = f"{acc['session']}.session"
                    if os.path.exists(session_file):
                        client = await get_client_for_account(acc, user_id)
                        if client:
                            ONLINE_STATUS[acc['phone']] = True
                except:
                    continue
    except:
        pass

def main():
    os.makedirs("sessions", exist_ok=True)
    
    print("=" * 50)
    print("🤖 TELEGRAM GROWTH BOT")
    print("=" * 50)
    print("✅ Direct Access - No Channel Check")
    print("✅ All Features Working")
    print("✅ 24/7 Online Status")
    print("=" * 50)
    
    # Start reconnection
    import threading
    def start_reconnect():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(reconnect_accounts())
    
    thread = threading.Thread(target=start_reconnect)
    thread.daemon = True
    thread.start()
    
    try:
        app = Application.builder().token(BOT_TOKEN).build()
        
        app.add_handler(CommandHandler("start", start))
        app.add_handler(CallbackQueryHandler(button_callback))
        app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
        
        print("🤖 Bot running...")
        print("👉 Use /start to begin")
        print("=" * 50)
        
        app.run_polling(drop_pending_updates=True)
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == '__main__':
    main()