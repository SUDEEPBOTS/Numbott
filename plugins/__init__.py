from telethon import events
from database import is_admin
from utils.helpers import ensure_fsub
from utils.states import active_orders
from plugins.start import register_start
from plugins.profile import register_profile
from plugins.deposit import register_deposit
from plugins.buy import register_buy
from plugins.admin import register_admin
from plugins.admin_actions import register_admin_actions
from plugins.callbacks import register_callbacks
from plugins.smm import register_smm
from plugins.source_codes import register_source_codes
from plugins.panels import register_panels

_FSUB_EXEMPT_CB_PREFIXES = (
    b"verify_join",
    b"tc_accept",
    b"tc_reject",
    b"cancel_action",
    b"adm_",
    b"dep_acc|",
    b"dep_rej|",
    b"dkp|",
    b"cancel_order|",
    b"get_otp_again|",
    b"finish_order|",
    b"logout_bot|",
    b"chg_num|",
    b"back_to_order|",
)

_FSUB_PROTECTED_TEXTS = {
    "🛒 𝐁ᴜʏ 𝐀ᴄᴄᴏᴜɴᴛ", "🛒 buy account", "📁 buy sessions",
    "💳 𝐃ᴇᴘᴏsɪᴛ", "💳 deposit",
    "👤 𝐏ʀᴏғɪʟᴇ", "👤 profile", "my stats",
    "📦 𝐌ʏ 𝐎ʀᴅᴇʀs", "📦 my orders",
    "💰 𝐁ᴀʟᴀɴᴄᴇ", "💰 balance",
    "📊 𝐒ᴛᴏᴄᴋ", "📊 stock",
    "🎁 𝐑ᴇғᴇʀ", "🎁 refer", "🎁 refer & earn",
}

def register_fsub_middleware(bot):
    @bot.on(events.CallbackQuery)
    async def _fsub_cb_guard(e):
        data = e.data or b""
        if any(data.startswith(prefix) for prefix in _FSUB_EXEMPT_CB_PREFIXES):
            return
        if not await ensure_fsub(bot, e, is_admin):
            raise events.StopPropagation

    @bot.on(events.NewMessage)
    async def _fsub_msg_guard(e):
        text = (e.text or "").strip().lower()
        if text not in _FSUB_PROTECTED_TEXTS:
            return
        if not await ensure_fsub(bot, e, is_admin):
            raise events.StopPropagation

def register_all_handlers(bot):
    register_fsub_middleware(bot)
    register_start(bot)
    register_profile(bot)
    register_deposit(bot)
    register_buy(bot)
    register_admin(bot)
    register_admin_actions(bot)
    register_callbacks(bot)
    register_smm(bot)
    register_source_codes(bot)
    register_panels(bot)
