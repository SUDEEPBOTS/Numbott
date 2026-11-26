import os
import sys
import unittest
from types import SimpleNamespace

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

# Provide dummy Telegram credentials before importing config/database for isolated unit testing
os.environ.setdefault("API_ID", "123456")
os.environ.setdefault("API_HASH", "0123456789abcdef0123456789abcdef")
os.environ.setdefault("BOT_TOKEN", "123456:TESTTOKEN")
os.environ.setdefault("ADMIN_ID", "999999")
os.environ.setdefault("TERMS_URL", "")

try:
    from telethon.errors import UserNotParticipantError
    from telethon.tl.functions.channels import GetParticipantRequest
    from telethon.tl.functions.messages import GetFullChatRequest
except ImportError:
    import types

    telethon_mod = types.ModuleType("telethon")

    class _Button:
        @staticmethod
        def inline(text, data=None, **kwargs):
            return SimpleNamespace(text=text, data=data, **kwargs)

        @staticmethod
        def url(text, url, **kwargs):
            return SimpleNamespace(text=text, url=url, **kwargs)

    class _Client:
        def __init__(self, *args, **kwargs):
            pass

    telethon_mod.Button = _Button
    telethon_mod.TelegramClient = _Client
    telethon_mod.events = SimpleNamespace(
        CallbackQuery=type("CallbackQuery", (), {"Event": object}),
        NewMessage=object,
        StopPropagation=type("StopPropagation", (Exception,), {}),
    )
    telethon_mod.types = types.ModuleType("telethon.types")

    err_mod = types.ModuleType("telethon.errors")
    class UserNotParticipantError(Exception):
        def __init__(self, request=None):
            super().__init__("not participant")
    class ChatAdminRequiredError(Exception):
        pass
    class MessageNotModifiedError(Exception):
        pass
    err_mod.UserNotParticipantError = UserNotParticipantError
    err_mod.ChatAdminRequiredError = ChatAdminRequiredError
    err_mod.MessageNotModifiedError = MessageNotModifiedError

    tl_mod = types.ModuleType("telethon.tl")
    tl_types = types.ModuleType("telethon.tl.types")
    tl_types.ReplyKeyboardMarkup = object
    tl_types.KeyboardButtonRow = object
    tl_types.KeyboardButton = object
    tl_types.KeyboardButtonStyle = object
    tl_fns = types.ModuleType("telethon.tl.functions")
    tl_ch = types.ModuleType("telethon.tl.functions.channels")
    tl_msg = types.ModuleType("telethon.tl.functions.messages")

    class GetParticipantRequest:
        def __init__(self, channel, participant):
            self.channel = channel
            self.participant = participant

    class GetFullChatRequest:
        def __init__(self, chat_id):
            self.chat_id = chat_id

    tl_ch.GetParticipantRequest = GetParticipantRequest
    tl_msg.GetFullChatRequest = GetFullChatRequest
    tl_fns.channels = tl_ch
    tl_fns.messages = tl_msg
    tl_mod.types = tl_types
    tl_mod.functions = tl_fns
    telethon_mod.errors = err_mod
    telethon_mod.tl = tl_mod

    for name, mod in [
        ("telethon", telethon_mod),
        ("telethon.errors", err_mod),
        ("telethon.tl", tl_mod),
        ("telethon.tl.types", tl_types),
        ("telethon.tl.functions", tl_fns),
        ("telethon.tl.functions.channels", tl_ch),
        ("telethon.tl.functions.messages", tl_msg),
    ]:
        sys.modules[name] = mod

    dotenv_mod = types.ModuleType("dotenv")
    dotenv_mod.load_dotenv = lambda *a, **kw: None
    sys.modules.setdefault("dotenv", dotenv_mod)

import database
from utils import helpers, keyboards


class FakeBot:
    def __init__(self, joined_map):
        self.joined_map = joined_map
        self.sent = []

    async def __call__(self, request):
        if isinstance(request, GetParticipantRequest):
            key = str(request.channel)
            if not self.joined_map.get(key, False):
                raise UserNotParticipantError(request=request)
            return SimpleNamespace(participant=True)
        if isinstance(request, GetFullChatRequest):
            key = f"-{request.chat_id}"
            members = [SimpleNamespace(user_id=111)] if self.joined_map.get(key, False) else []
            return SimpleNamespace(full_chat=SimpleNamespace(participants=SimpleNamespace(participants=members)))
        return None

    async def get_entity(self, ch_id):
        return ch_id

    async def send_message(self, chat_id, msg, buttons=None, **kwargs):
        self.sent.append((chat_id, msg, buttons))


class FakeEvent:
    def __init__(self, uid, data=None):
        self.sender_id = uid
        self.chat_id = uid
        if data is not None:
            self.data = data
        self.answers = []

    async def answer(self, text, alert=False):
        self.answers.append((text, alert))


class FSubAndConfigTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        database.cur.execute("DELETE FROM settings WHERE key IN ('fsub_status', 'fsub_channels', 'fsub_urls', 'support_url', 'upi_id')")
        database.db.commit()
        helpers.invalidate_fsub_cache(111)

    def tearDown(self):
        database.cur.execute("DELETE FROM settings WHERE key IN ('fsub_status', 'fsub_channels', 'fsub_urls', 'support_url', 'upi_id')")
        database.db.commit()
        helpers.invalidate_fsub_cache(111)
        # Clean up any dummy sqlite session created by Telethon init
        sess_file = os.path.join(ROOT_DIR, "bot_session.session")
        if os.path.exists(sess_file) and os.path.getsize(sess_file) < 64 * 1024:
            try:
                os.remove(sess_file)
            except OSError:
                pass

    def test_fsub_pairs_never_drop_channel_when_url_missing(self):
        database.set_fsub_data(["@public_ch", "-1001234567890"], ["", "t.me/+InviteHash"])
        pairs = database.get_fsub_pairs()
        self.assertEqual(
            pairs,
            [
                ("@public_ch", "https://t.me/public_ch"),
                ("-1001234567890", "https://t.me/+InviteHash"),
            ],
        )

    def test_add_fsub_rejects_placeholders_and_normalizes(self):
        self.assertFalse(database.add_fsub_channel("<channel_id>", "https://t.me/foo"))
        self.assertTrue(database.add_fsub_channel("-100987654321", "t.me/+SecretInvite"))
        self.assertEqual(database.get_fsub_pairs(), [("-100987654321", "https://t.me/+SecretInvite")])
        database.remove_fsub_channel(0)
        self.assertEqual(database.get_fsub_pairs(), [])

    def test_set_support_url_inserts_when_missing(self):
        database.set_support_url("@MySupport")
        self.assertEqual(database.get_support_url(), "https://t.me/MySupport")

    def test_set_and_get_upi_id(self):
        database.set_upi_id("merchant@okicici")
        self.assertEqual(database.get_upi_id(), "merchant@okicici")

    def test_terms_buttons_never_emit_empty_url(self):
        rows = keyboards.get_terms_buttons()
        terms_btn = rows[0][0]
        self.assertTrue(terms_btn.url.startswith("https://"))

    async def test_unjoined_channels_cannot_be_bypassed_without_urls(self):
        # Set channel directly in DB without join URL
        database.cur.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('fsub_status', 'on')")
        database.cur.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('fsub_channels', '-100555111222')")
        database.cur.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('fsub_urls', '')")
        database.db.commit()

        bot = FakeBot({"-100555111222": False})
        joined = await helpers.check_channel_joined(bot, 111, lambda uid: False)
        unjoined = await helpers.get_unjoined_channels(bot, 111, is_admin_func=lambda uid: False)
        self.assertFalse(joined)
        self.assertEqual(len(unjoined), 1)
        self.assertTrue(unjoined[0][0].startswith("https://"))

    async def test_ensure_fsub_blocks_unjoined_and_respects_basic_group(self):
        database.set_fsub_status("on")
        database.set_fsub_data(["-987654"], ["https://t.me/+Grp"])
        bot = FakeBot({"-987654": False})
        ev = FakeEvent(111, data=b"open_buy_categories")

        allowed = await helpers.ensure_fsub(bot, ev, lambda uid: False)
        self.assertFalse(allowed)
        self.assertEqual(len(bot.sent), 1)
        self.assertEqual(len(ev.answers), 1)

        # Now user joins basic group -> cache was empty, should allow
        bot.joined_map["-987654"] = True
        allowed_after = await helpers.ensure_fsub(bot, ev, lambda uid: False)
        self.assertTrue(allowed_after)


if __name__ == "__main__":
    unittest.main()
