# trade_bot.py
# ربات مدیریت سرمایه + سیگنال + معاملات کاغذی
# بدون اتصال خودکار به ایزی‌تریدر | بدون تضمین سود

import json
import os
from datetime import datetime

DATA_FILE = "trade_bot_data.json"

# -------- تنظیمات پیش‌فرض (قابل تغییر در منو) --------
DEFAULT = {
    "capital": 100_000_000,          # سرمایه کل (تومان)
    "risk_per_trade_pct": 1.0,       # حداکثر ریسک هر معامله ٪
    "max_positions": 4,              # حداکثر موقعیت باز
    "stop_loss_pct": 4.0,            # حد ضرر ٪
    "take_profit_pct": 10.0,         # حد سود ٪
    "cash": 100_000_000,
    "positions": {},                 # symbol -> {qty, entry, stop, tp, risk_amount}
    "history": [],
    "price_history": {},             # symbol -> [prices] برای سیگنال
}

def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M")

def load():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        for k, v in DEFAULT.items():
            if k not in data:
                data[k] = v
        return data
    return json.loads(json.dumps(DEFAULT))

def save(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def money(n):
    return f"{int(n):,}".replace(",", "٬") + " تومان"

def pct(n):
    return f"{n:.2f}٪"

# -------- مدیریت سرمایه --------
def position_size(data, entry_price):
    """حجم خرید بر اساس ریسک ۱٪ و حد ضرر"""
    capital = data["capital"]
    risk_pct = data["risk_per_trade_pct"] / 100.0
    sl_pct = data["stop_loss_pct"] / 100.0
    if entry_price <= 0 or sl_pct <= 0:
        return 0, 0, 0

    risk_amount = capital * risk_pct
    loss_per_share = entry_price * sl_pct
    qty = int(risk_amount / loss_per_share)
    if qty < 1:
        qty = 0
    cost = qty * entry_price
    # اگر پول نقد کافی نبود
    if cost > data["cash"]:
        qty = int(data["cash"] / entry_price)
        cost = qty * entry_price
        risk_amount = qty * loss_per_share
    stop = entry_price * (1 - sl_pct)
    tp = entry_price * (1 + data["take_profit_pct"] / 100.0)
    return qty, stop, tp, risk_amount, cost

# -------- سیگنال ساده --------
def add_price(data, symbol, price):
    h = data["price_history"].setdefault(symbol, [])
    h.append(float(price))
    # فقط ۶۰ نقطه آخر
    data["price_history"][symbol] = h[-60:]

def sma(values, period):
    if len(values) < period:
        return None
    return sum(values[-period:]) / period

def rsi(values, period=14):
    if len(values) < period + 1:
        return None
    gains, losses = [], []
    for i in range(-period, 0):
        diff = values[i] - values[i - 1]
        gains.append(max(diff, 0))
        losses.append(max(-diff, 0))
    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))

def signal(data, symbol):
    prices = data["price_history"].get(symbol, [])
    if len(prices) < 20:
        return "صبر", f"داده کم است ({len(prices)}/20). چند قیمت دیگر وارد کن."

    s5 = sma(prices, 5)
    s20 = sma(prices, 20)
    r = rsi(prices, 14)
    last = prices[-1]
    prev_s5 = sma(prices[:-1], 5) if len(prices) > 20 else None
    prev_s20 = sma(prices[:-1], 20) if len(prices) > 20 else None

    reasons = []
    action = "صبر"

    # کراس میانگین
    if prev_s5 is not None and prev_s20 is not None:
        if prev_s5 <= prev_s20 and s5 > s20:
            action = "خرید"
            reasons.append("کراس صعودی میانگین ۵ از ۲۰")
        elif prev_s5 >= prev_s20 and s5 < s20:
            action = "فروش"
            reasons.append("کراس نزولی میانگین ۵ از ۲۰")

    if r is not None:
        reasons.append(f"RSI={r:.1f}")
        if r < 30 and action != "فروش":
            action = "خرید"
            reasons.append("RSI اشباع فروش")
        elif r > 70 and action != "خرید":
            action = "فروش"
            reasons.append("RSI اشباع خرید")

    if s5 and s20:
        reasons.append(f"SMA5={s5:.0f} | SMA20={s20:.0f} | قیمت={last:.0f}")

    return action, " | ".join(reasons)

# -------- معاملات کاغذی --------
def paper_buy(data, symbol, price):
    symbol = symbol.strip().upper()
    if symbol in data["positions"]:
        return "این سهم از قبل موقعیت باز دارد."
    if len(data["positions"]) >= data["max_positions"]:
        return f"حداکثر {data['max_positions']} موقعیت همزمان مجاز است."

    qty, stop, tp, risk_amount, cost = position_size(data, price)
    if qty < 1:
        return "حجم محاسبه‌شده صفر است (سرمایه/ریسک/قیمت را چک کن)."

    data["cash"] -= cost
    data["positions"][symbol] = {
        "qty": qty,
        "entry": price,
        "stop": round(stop, 1),
        "tp": round(tp, 1),
        "risk_amount": risk_amount,
        "time": now(),
    }
    data["history"].append({
        "time": now(), "side": "خرید", "symbol": symbol,
        "qty": qty, "price": price, "cost": cost
    })
    return (
        f"خرید کاغذی {symbol}\n"
        f"تعداد: {qty}\n"
        f"قیمت: {money(price)}\n"
        f"ارزش: {money(cost)}\n"
        f"حد ضرر: {money(stop)}\n"
        f"حد سود: {money(tp)}\n"
        f"ریسک تقریبی: {money(risk_amount)}\n"
        f"نقد باقی: {money(data['cash'])}"
    )

def paper_sell(data, symbol, price):
    symbol = symbol.strip().upper()
    if symbol not in data["positions"]:
        return "موقعیت بازی برای این سهم نیست."
    pos = data["positions"].pop(symbol)
    revenue = pos["qty"] * price
    data["cash"] += revenue
    pnl = revenue - pos["qty"] * pos["entry"]
    data["history"].append({
        "time": now(), "side": "فروش", "symbol": symbol,
        "qty": pos["qty"], "price": price, "pnl": pnl
    })
    sign = "سود" if pnl >= 0 else "زیان"
    return (
        f"فروش کاغذی {symbol}\n"
        f"تعداد: {pos['qty']}\n"
        f"ورود: {money(pos['entry'])} → خروج: {money(price)}\n"
        f"{sign}: {money(abs(pnl))}\n"
        f"نقد: {money(data['cash'])}"
    )

def check_stops(data, symbol, price):
    symbol = symbol.strip().upper()
    if symbol not in data["positions"]:
        return None
    pos = data["positions"][symbol]
    if price <= pos["stop"]:
        return paper_sell(data, symbol, price) + "\n[خروج خودکار کاغذی: حد ضرر]"
    if price >= pos["tp"]:
        return paper_sell(data, symbol, price) + "\n[خروج خودکار کاغذی: حد سود]"
    return None

def portfolio_value(data, marks: dict):
    """marks: {symbol: last_price}"""
    total = data["cash"]
    lines = []
    for sym, pos in data["positions"].items():
        px = marks.get(sym, pos["entry"])
        val = pos["qty"] * px
        pnl = val - pos["qty"] * pos["entry"]
        total += val
        lines.append(
            f"{sym}: {pos['qty']} × {money(px)} | ورود {money(pos['entry'])} | "
            f"PnL {money(pnl)} | SL {money(pos['stop'])} | TP {money(pos['tp'])}"
        )
    return total, lines

# -------- منو --------
def show_settings(data):
    print("\n=== تنظیمات ===")
    print(f"سرمایه مرجع: {money(data['capital'])}")
    print(f"نقد: {money(data['cash'])}")
    print(f"ریسک هر معامله: {pct(data['risk_per_trade_pct'])}")
    print(f"حد ضرر: {pct(data['stop_loss_pct'])} | حد سود: {pct(data['take_profit_pct'])}")
    print(f"حداکثر موقعیت: {data['max_positions']}")
    print(f"موقعیت‌های باز: {len(data['positions'])}")

def menu():
    data = load()
    print("=" * 50)
    print("ربات مدیریت سرمایه + سیگنال + معامله کاغذی")
    print("بدون اتصال ایزی‌تریدر | بدون تضمین سود")
    print("=" * 50)

    while True:
        print("""
[1] تنظیم سرمایه و ریسک
[2] ثبت قیمت سهم (برای سیگنال)
[3] گرفتن سیگنال
[4] خرید کاغذی
[5] فروش کاغذی
[6] بررسی حد ضرر/سود با قیمت فعلی
[7] وضعیت پرتفوی
[8] تاریخچه
[9] ریست کامل داده
[0] خروج
""")
        choice = input("انتخاب: ").strip()

        if choice == "1":
            try:
                cap = float(input("سرمایه کل (تومان): ").replace(",", ""))
                risk = float(input("ریسک هر معامله ٪ (مثلا 1): "))
                sl = float(input("حد ضرر ٪ (مثلا 4): "))
                tp = float(input("حد سود ٪ (مثلا 10): "))
                mx = int(input("حداکثر تعداد موقعیت همزمان: "))
                # اگر اولین بار است cash را با سرمایه هماهنگ کن
                if not data["positions"] and abs(data["cash"] - data["capital"]) < 1:
                    data["cash"] = cap
                data["capital"] = cap
                data["risk_per_trade_pct"] = risk
                data["stop_loss_pct"] = sl
                data["take_profit_pct"] = tp
                data["max_positions"] = mx
                save(data)
                print("ذخیره شد.")
                show_settings(data)
            except Exception as e:
                print("خطا در ورودی:", e)

        elif choice == "2":
            sym = input("نماد (مثلاً شپنا): ").strip().upper()
            try:
                price = float(input("قیمت فعلی: ").replace(",", ""))
                add_price(data, sym, price)
                # بررسی حد ضرر اگر موقعیت دارد
                auto = check_stops(data, sym, price)
                save(data)
                print(f"قیمت {sym} ثبت شد: {money(price)} | تعداد داده: {len(data['price_history'].get(sym, []))}")
                if auto:
                    print(auto)
            except Exception as e:
                print("خطا:", e)

        elif choice == "3":
            sym = input("نماد: ").strip().upper()
            action, reason = signal(data, sym)
            print(f"\nسیگنال {sym}: {action}")
            print("دلیل:", reason)
            prices = data["price_history"].get(sym, [])
            if prices:
                last = prices[-1]
                qty, stop, tp, risk_amount, cost = position_size(data, last)
                print("--- اگر بخری (کاغذی) ---")
                print(f"تعداد پیشنهادی: {qty}")
                print(f"ارزش تقریبی: {money(cost)}")
                print(f"حد ضرر: {money(stop)} | حد سود: {money(tp)}")
                print(f"ریسک تقریبی: {money(risk_amount)}")

        elif choice == "4":
            sym = input("نماد: ").strip().upper()
            try:
                price = float(input("قیمت خرید: ").replace(",", ""))
                add_price(data, sym, price)
                print(paper_buy(data, sym, price))
                save(data)
            except Exception as e:
                print("خطا:", e)

        elif choice == "5":
            sym = input("نماد: ").strip().upper()
            try:
                price = float(input("قیمت فروش: ").replace(",", ""))
                add_price(data, sym, price)
                print(paper_sell(data, sym, price))
                save(data)
            except Exception as e:
                print("خطا:", e)

        elif choice == "6":
            sym = input("نماد: ").strip().upper()
            try:
                price = float(input("قیمت فعلی: ").replace(",", ""))
                add_price(data, sym, price)
                msg = check_stops(data, sym, price)
                save(data)
                print(msg if msg else "حد ضرر/سود زده نشده؛ موقعیت همچنان باز است.")
            except Exception as e:
                print("خطا:", e)

        elif choice == "7":
            marks = {}
            for sym in list(data["positions"].keys()):
                raw = input(f"قیمت فعلی {sym} (خالی=قیمت ورود): ").strip()
                if raw:
                    marks[sym] = float(raw.replace(",", ""))
            total, lines = portfolio_value(data, marks)
            show_settings(data)
            print("\n--- موقعیت‌ها ---")
            if not lines:
                print("موقعیت بازی نیست.")
            else:
                for ln in lines:
                    print(ln)
            print(f"\nارزش کل تقریبی پرتفوی: {money(total)}")
            print(f"بازده از سرمایه مرجع: {pct((total - data['capital']) / data['capital'] * 100)}")

        elif choice == "8":
            if not data["history"]:
                print("تاریخچه‌ای نیست.")
            else:
                for h in data["history"][-30:]:
                    print(h)

        elif choice == "9":
            if input("مطمئنی؟ yes بنویس: ").strip().lower() == "yes":
                data = json.loads(json.dumps(DEFAULT))
                save(data)
                print("ریست شد.")

        elif choice == "0":
            save(data)
            print("خداحافظ.")
            break
        else:
            print("گزینه نامعتبر")

if __name__ == "__main__":
    menu()