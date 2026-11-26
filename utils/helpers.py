import random
import asyncio
import time
from telethon import Button
from telethon.errors import UserNotParticipantError, ChatAdminRequiredError
from telethon.tl.functions.channels import GetParticipantRequest
from telethon.tl.functions.messages import GetFullChatRequest
from telethon.tl import types, functions
from database import get_fsub_pairs, get_fsub_urls, get_fsub_status, get_support_url, normalize_join_url
from config import logger, TERMS_URL, JOIN_URLS, PE_FLOWER, PE_LOCATION

_fsub_verified_cache = {}
FSUB_CACHE_TTL_SECONDS = 60

def invalidate_fsub_cache(uid):
    _fsub_verified_cache.pop(uid, None)

def get_safe_terms_url():
    clean = normalize_join_url(TERMS_URL)
    return clean if clean else get_support_url()

def get_primary_channel_url():
    urls = get_fsub_urls()
    if urls:
        return urls[0]
    if JOIN_URLS:
        clean = normalize_join_url(JOIN_URLS[0])
        if clean:
            return clean
    return get_support_url()

async def _is_user_participant(bot, ch_str, uid):
    ch_id = int(ch_str) if (ch_str.startswith('-') and ch_str[1:].isdigit()) or ch_str.isdigit() else ch_str
    # Basic Telegram groups have negative IDs that do NOT start with -100
    if isinstance(ch_id, int) and ch_id < 0 and not ch_str.startswith('-100'):
        full = await bot(GetFullChatRequest(chat_id=abs(ch_id)))
        participants = getattr(getattr(full, "full_chat", None), "participants", None)
        members = getattr(participants, "participants", None) or []
        if not any(getattr(p, "user_id", None) == uid for p in members):
            raise UserNotParticipantError(request=None)
        return
    try:
        await bot(GetParticipantRequest(channel=ch_id, participant=uid))
    except ValueError:
        entity = await bot.get_entity(ch_id)
        await bot(GetParticipantRequest(channel=entity, participant=uid))

async def check_channel_joined(bot, uid, is_admin_func):
    """Returns True if all required channels/groups are joined, False otherwise."""
    if is_admin_func and is_admin_func(uid):
        return True
    unjoined = await get_unjoined_channels(bot, uid, is_admin_func=is_admin_func)
    return len(unjoined) == 0

async def get_unjoined_channels(bot, uid, is_admin_func=None):
    """Returns list of (url, index) for channels/groups the user has NOT joined."""
    if is_admin_func and is_admin_func(uid):
        return []
    if get_fsub_status() == 'off':
        return []

    pairs = get_fsub_pairs()
    if not pairs:
        return []

    unjoined = []
    for i, (ch, url) in enumerate(pairs):
        try:
            await _is_user_participant(bot, ch, uid)
        except UserNotParticipantError:
            unjoined.append((url or get_support_url(), i + 1))
        except ChatAdminRequiredError:
            logger.error(f"Bot is not admin in Must-Join channel: {ch}")
            continue
        except Exception as e:
            logger.error(f"Error checking channel {ch}: {e}")
            continue

    if not unjoined:
        _fsub_verified_cache[uid] = time.time() + FSUB_CACHE_TTL_SECONDS
    else:
        _fsub_verified_cache.pop(uid, None)
    return unjoined

def build_fsub_prompt(unjoined):
    from utils.keyboards import style_btn
    remaining = len(unjoined)
    msg = (
        f"<blockquote>{PE_FLOWER} <b>𝐘ᴏᴜ ᴍᴜsᴛ ᴊᴏɪɴ ᴏᴜʀ ᴄʜᴀɴɴᴇʟs & ɢʀᴏᴜᴘ ғɪʀsᴛ!</b></blockquote>\n"
        f"<blockquote>{PE_LOCATION} {remaining} ᴄʜᴀɴɴᴇʟ(s)/ɢʀᴏᴜᴘ(s) ʀᴇᴍᴀɪɴɪɴɢ. 𝐉ᴏɪɴ ᴀɴᴅ ᴛᴀᴘ <b>𝐕ᴇʀɪғʏ 𝐉ᴏɪɴᴇᴅ</b>.</blockquote>"
    )
    buttons = []
    for url, idx in unjoined:
        btn_label = "💬 𝐉ᴏɪɴ 𝐆ʀᴏᴜᴘ" if ("+" in url or "joinchat" in url or idx == 2) else "📢 𝐉ᴏɪɴ 𝐂ʜᴀɴɴᴇʟ"
        buttons.append([Button.url(btn_label, url)])
    buttons.append([style_btn("𝐕ᴇʀɪғʏ 𝐉ᴏɪɴᴇᴅ", b"verify_join", "success", icon=6129627894349045589)])
    return msg, buttons

async def ensure_fsub(bot, event, is_admin_func):
    """Returns True if user can proceed, or prompts Must-Join and returns False."""
    uid = getattr(event, "sender_id", None)
    if not uid or (is_admin_func and is_admin_func(uid)):
        return True
    if get_fsub_status() == 'off' or not get_fsub_pairs():
        return True
    if _fsub_verified_cache.get(uid, 0) > time.time():
        return True

    unjoined = await get_unjoined_channels(bot, uid, is_admin_func=is_admin_func)
    if not unjoined:
        return True

    msg, buttons = build_fsub_prompt(unjoined)
    try:
        if hasattr(event, "data"):
            await event.answer(f"❌ Please join {len(unjoined)} required channel(s)/group(s) first!", alert=True)
        await bot.send_message(event.chat_id, msg, buttons=buttons)
    except Exception as ex:
        logger.error(f"Failed sending FSub prompt to {uid}: {ex}")
    return False

SMALL_CAPS_MAP = {
    'A': '𝐀', 'B': '𝐁', 'C': '𝐂', 'D': '𝐃', 'E': '𝐄', 'F': '𝐅', 'G': '𝐆', 'H': '𝐇', 'I': '𝐈', 'J': '𝐉', 'K': '𝐊', 'L': '𝐋', 'M': '𝐌', 'N': '𝐍', 'O': '𝐎', 'P': '𝐏', 'Q': '𝐐', 'R': '𝐑', 'S': '𝐒', 'T': '𝐓', 'U': '𝐔', 'V': '𝐕', 'W': '𝐖', 'X': '𝐗', 'Y': '𝐘', 'Z': '𝐙',
    'a': 'ᴀ', 'b': 'ʙ', 'c': 'ᴄ', 'd': 'ᴅ', 'e': 'ᴇ', 'f': 'ғ', 'g': 'ɢ', 'h': 'ʜ', 'i': 'ɪ', 'j': 'ᴊ', 'k': 'ᴋ', 'l': 'ʟ', 'm': 'ᴍ', 'n': 'ɴ', 'o': 'ᴏ', 'p': 'ᴘ', 'q': 'ǫ', 'r': 'ʀ', 's': 's', 't': 'ᴛ', 'u': 'ᴜ', 'v': 'ᴠ', 'w': 'ᴡ', 'x': 'x', 'y': 'ʏ', 'z': 'ᴢ'
}

def to_small_caps(text):
    if not text: return ""
    return "".join(SMALL_CAPS_MAP.get(c, c) for c in str(text))

async def send_preview_on_top(bot, peer, message, url, buttons=None, edit_msg_id=None):
    """Sends or edits a message with WebPage link preview inverted ON TOP."""
    try:
        text, entities = await bot._parse_message_text(message, 'html')
        markup = bot.build_reply_markup(buttons) if buttons else None
        peer_obj = await bot.get_input_entity(peer)
        media_obj = types.InputMediaWebPage(url=url, force_large_media=True)
        
        if edit_msg_id:
            try:
                return await bot(functions.messages.EditMessageRequest(
                    peer=peer_obj,
                    id=edit_msg_id,
                    message=text,
                    entities=entities,
                    media=media_obj,
                    invert_media=True,
                    reply_markup=markup
                ))
            except Exception as e:
                logger.error(f"Edit invert_media error: {e}")
                
        return await bot(functions.messages.SendMediaRequest(
            peer=peer_obj,
            media=media_obj,
            message=text,
            entities=entities,
            invert_media=True,
            reply_markup=markup,
            random_id=random.randint(0, 2**63 - 1)
        ))
    except Exception as ex:
        logger.error(f"send_preview_on_top fallback: {ex}")
        if edit_msg_id:
            try: return await bot.edit_message(peer, edit_msg_id, message, buttons=buttons, parse_mode='html', link_preview=True)
            except: pass
        return await bot.send_message(peer, message, buttons=buttons, parse_mode='html', link_preview=True)

async def send_welcome_sticker(bot, chat_id):
    """Sends a local welcome animated sticker with Telethon colored & premium custom emoji reply keyboard."""
    import os
    from config import logger
    from utils.keyboards import get_persistent_menu
    from telethon.tl.types import ReplyKeyboardMarkup
    
    markup = bot.build_reply_markup(get_persistent_menu(chat_id))
    if isinstance(markup, ReplyKeyboardMarkup):
        markup.resize = True
        markup.persistent = False
    
    sticker_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "welcome_sticker.tgs")
    if os.path.exists(sticker_path):
        try:
            await bot.send_file(chat_id, sticker_path, buttons=markup)
            return True
        except Exception as e:
            logger.error(f"Error sending local sticker: {e}")
            
    try:
        await bot.send_message(chat_id, "⚡ <b>Menu Keyboard Active</b>", parse_mode="html", buttons=markup)
        return True
    except Exception as e:
        logger.error(f"Fallback keyboard error: {e}")
        return False


