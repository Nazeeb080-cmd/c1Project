import threading
import config

try:
    import requests
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False


def send_message(text: str):
    if not config.TELEGRAM_ENABLED:
        return
    if not REQUESTS_AVAILABLE:
        print("   ⚠️ 'requests' not installed. Run: pip install requests")
        return
    if not config.TELEGRAM_BOT_TOKEN or not config.TELEGRAM_CHAT_ID:
        return
    thread = threading.Thread(target=_send, args=(text,), daemon=True)
    thread.start()


def _send(text: str):
    try:
        url = f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/sendMessage"
        payload = {"chat_id": config.TELEGRAM_CHAT_ID, "text": text, "parse_mode": "HTML"}
        response = requests.post(url, json=payload, timeout=10)
        if not response.ok:
            print(f"   ⚠️ Telegram send failed: {response.text}")
    except Exception as e:
        print(f"   ⚠️ Telegram error: {e}")


def send_test_message() -> bool:
    if not REQUESTS_AVAILABLE:
        return False
    try:
        url = f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/sendMessage"
        payload = {
            "chat_id": config.TELEGRAM_CHAT_ID,
            "text": "✅ <b>XAUUSD Bot Connected!</b>\nTelegram notifications are working.",
            "parse_mode": "HTML"
        }
        response = requests.post(url, json=payload, timeout=10)
        return response.ok
    except Exception:
        return False


def setup():
    import time as _time
    import random

    if not REQUESTS_AVAILABLE:
        print("   ⚠️ 'requests' not installed. Run: pip install requests")
        return

    print("\n📱 Telegram Notification Setup")
    token = config.TELEGRAM_BOT_TOKEN

    r = requests.get(f"https://api.telegram.org/bot{token}/getMe", timeout=10)
    if not r.ok:
        print("   ❌ Bot token error. Contact the developer.")
        return

    bot_username = r.json().get('result', {}).get('username', 'the bot')
    pin = str(random.randint(100000, 999999))

    requests.get(f"https://api.telegram.org/bot{token}/getUpdates?offset=-1", timeout=10)

    print(f"\n   🔐 Your verification PIN: {pin}")
    print(f"   👉 Open Telegram and send this to @{bot_username}:")
    print(f"      /start {pin}")
    print("   ⏳ Waiting...", end="", flush=True)

    chat_id = None
    user_name = "User"
    for _ in range(30):
        _time.sleep(2)
        print(".", end="", flush=True)
        try:
            r = requests.get(
                f"https://api.telegram.org/bot{token}/getUpdates?timeout=1", timeout=10)
            if r.ok:
                for update in r.json().get('result', []):
                    msg = update.get('message', {})
                    if msg.get('text', '').strip() == f"/start {pin}":
                        chat_id = str(msg['chat']['id'])
                        user_name = msg['from'].get('first_name', 'User')
                        break
                if chat_id:
                    break
        except Exception:
            pass

    print()

    if not chat_id:
        print(f"   ❌ Timed out. Make sure you sent '/start {pin}' to @{bot_username}")
        return

    config.TELEGRAM_CHAT_ID = chat_id
    config.TELEGRAM_ENABLED = True
    print(f"   ✅ Connected to {user_name}!")

    if send_test_message():
        print("   ✅ Telegram notifications enabled!")
    else:
        print("   ❌ Failed to send confirmation message")
        config.TELEGRAM_ENABLED = False


def notify_trade_placed(case_type, entry, sl, tp, lot, sl_pips, tp_pips, mode):
    send_message(
        f"🚀 <b>{case_type} TRADE PLACED</b> ({mode})\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"📍 Entry: <b>{entry:.2f}</b>\n"
        f"🔴 SL: {sl:.2f} ({sl_pips:.0f}p)\n"
        f"🟢 TP: {tp:.2f} ({tp_pips:.0f}p)\n"
        f"📦 Lot: {lot}\n"
        f"💎 Symbol: XAUUSD"
    )


def notify_order_filled(case_type, ticket):
    send_message(f"✅ <b>{case_type} ORDER FILLED</b>\nTicket: {ticket}")


def notify_sl_hit(case_type, exit_price, profit, exit_time=""):
    send_message(
        f"❌ <b>{case_type} STOP LOSS HIT</b>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"📍 Exit: {exit_price:.2f}\n"
        f"💰 P/L: <b>${profit:.2f}</b>\n"
        f"🕐 {exit_time}"
    )


def notify_tp_hit(case_type, exit_price, profit, exit_time=""):
    send_message(
        f"✅ <b>{case_type} TAKE PROFIT HIT</b>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"📍 Exit: {exit_price:.2f}\n"
        f"💰 P/L: <b>${profit:.2f}</b>\n"
        f"🕐 {exit_time}"
    )


def notify_tp_approaching(case_type, price, time_info=""):
    send_message(
        f"📢 <b>{case_type} — 80% TARGET REACHED</b>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"📍 Price: {price:.2f}\n"
        f"🕐 {time_info}\n"
        f"⚠️ Consider manual intervention"
    )
