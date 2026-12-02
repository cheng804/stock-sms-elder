"""
response_formatter.py - 回覆格式化模組

將股票資料依據規則引擎轉換成長輩友善的白話文簡訊。
不依賴任何外部 AI 服務，純本地邏輯。

========================================
教育用途聲明 / Educational Use Declaration
========================================
本服務使用 FinMind 開源資料，僅供教育展示用途。
資料僅供參考，不構成投資建議。
========================================
"""

from typing import Optional
from datetime import datetime


# 教育用途免責聲明（動態根據資料來源）
def _get_disclaimer(stock_info: dict) -> str:
    source = stock_info.get("data_source", "")
    if "Fugle" in source:
        return "\n\n[資料僅供參考｜Fugle]"
    return "\n\n[資料僅供參考｜FinMind]"


def _clean_code(code: str) -> str:
    """移除 .TW / .TWO 後綴"""
    return code.replace(".TWO", "").replace(".TW", "")


def _is_just_closed() -> bool:
    """判斷現在是否為剛收盤的空窗期（13:30–14:00）"""
    import pytz
    tw = pytz.timezone("Asia/Taipei")
    now = datetime.now(tw)
    if now.weekday() >= 5:
        return False
    t = now.time()
    from datetime import time
    return time(13, 30) <= t <= time(14, 0)


def _get_time_label(stock_info: dict) -> str:
    """根據是否即時決定時間標籤"""
    is_realtime = stock_info.get("is_realtime", False)
    is_today    = stock_info.get("is_today", False)
    if is_realtime:
        return "🟢 盤中即時"
    elif is_today:
        return "🔵 今日收盤"
    else:
        last_date = stock_info.get("last_trade_date", "")
        return f"⚪ {last_date} 收盤" if last_date else "⚪ 最近收盤"


def _format_change_arrow(change: Optional[float]) -> str:
    if change is None:
        return "－"
    if change > 0:
        return f"▲{change:.2f}"
    if change < 0:
        return f"▼{abs(change):.2f}"
    return "持平"


def _format_change_pct(pct: Optional[float]) -> str:
    if pct is None or pct == 0:
        return ""
    sign = "+" if pct > 0 else ""
    return f"({sign}{pct:.2f}%)"


def format_simple_response(stock_info: dict, query_type: str, history: Optional[dict] = None) -> str:
    """不依賴 AI，直接格式化成簡訊文字。"""
    # 剛收盤空窗期（13:30-14:00），Fugle 資料尚未更新
    if not stock_info.get("success") or (
        _is_just_closed() and not stock_info.get("is_realtime") and not stock_info.get("is_today")
    ):
        if not stock_info.get("success"):
            error_msg = stock_info.get("error", "查詢失敗")
            return f"😅 找不到這支股票\n{error_msg}\n\n請確認代號是否正確，例如傳「2330」查台積電。"
        # 剛收盤空窗
        name = stock_info.get("name", stock_info.get("code", ""))
        code = _clean_code(stock_info.get("code", ""))
        return f"⏳ {name}（{code}）\n台股剛收盤，資料更新中，\n約 14:00 後再查即可取得今日收盤價。"

    name = stock_info.get("name", stock_info.get("code", "未知"))
    code = _clean_code(stock_info.get("code", ""))
    price = stock_info.get("price")
    change = stock_info.get("change")
    change_pct = stock_info.get("change_percent")

    price_str = f"{price:.2f}" if price is not None else "－"
    change_str = _format_change_arrow(change)
    pct_str = _format_change_pct(change_pct)

    if query_type == "price":
        is_prev = stock_info.get("is_prev_close", False)
        prefix = "昨收" if is_prev else "股價"
        time_label = _get_time_label(stock_info)
        lines = [
            f"📈 {name}",
            f"代號：{code}  {time_label}",
            f"{prefix}：{price_str} 元",
        ]
        # 漲跌資訊（無論是否昨日收盤都顯示）
        if change is not None and change_pct is not None:
            lines.append(f"漲跌：{change_str} {pct_str}")
        
        # 今日/昨日區間
        high = stock_info.get("high")
        low = stock_info.get("low")
        if high and low:
            range_label = "昨日區間" if is_prev else "今日區間"
            lines.append(f"{range_label}：{low:.2f}～{high:.2f}")

        # 均價分析（直接放在查價結果裡）
        avg_30d = history.get("avg_price") if history and history.get("success") else None
        if avg_30d and price:
            lines.append(f"近30天均價：{avg_30d:.2f} 元")
            diff_pct = (price - avg_30d) / avg_30d * 100
            if diff_pct < -5:
                lines.append("💡 現在比均價便宜，可考慮！")
            elif diff_pct > 5:
                lines.append("⚠️ 現在比均價貴，注意風險。")
            else:
                lines.append("目前股價在合理範圍。")

        # 爆量偵測
        avg_vol = history.get("avg_volume") if history and history.get("success") else None
        today_vol = history.get("today_volume") if history and history.get("success") else None
        if avg_vol and today_vol and avg_vol > 0:
            vol_ratio = today_vol / avg_vol
            if vol_ratio >= 2.0:
                lines.append(f"🔥 今日爆量！成交量是近期均量的 {vol_ratio:.1f} 倍，有大戶在動，請多留意！")

        if is_prev:
            # 判斷是否為最近交易日（非今日）或今日收盤
            last_trade_date = stock_info.get("last_trade_date")
            is_today = stock_info.get("is_today", False)
            
            if is_today:
                # 今日收盤價
                lines.append("（今日收盤價）")
            elif not is_today and last_trade_date:
                # 非今日資料，顯示日期
                from datetime import datetime, timezone, timedelta
                tw_now = datetime.now(timezone(timedelta(hours=8)))
                is_trading_day = tw_now.weekday() < 5
                
                try:
                    trade_date = datetime.strptime(last_trade_date, "%Y-%m-%d")
                    date_str = trade_date.strftime("%m/%d")
                    
                    # 如果是交易日收盤後但資料未更新
                    if is_trading_day and tw_now.hour >= 14:
                        lines.append(f"（{date_str} 收盤價，今日資料尚未更新）")
                    else:
                        lines.append(f"（{date_str} 收盤價，尚未開盤）")
                except:
                    lines.append("（最近交易日收盤價）")
            else:
                # 舊邏輯:判斷現在台灣時間，決定要顯示哪個提示
                from datetime import datetime, timezone, timedelta
                tw_now = datetime.now(timezone(timedelta(hours=8)))
                hour = tw_now.hour
                weekday = tw_now.weekday()
                is_trading_day = weekday < 5

                if is_trading_day and 9 <= hour < 14:
                    # 盤中但 yfinance 還沒更新
                    lines.append("（盤中資料尚未更新，以上為昨日收盤價）")
                elif is_trading_day and hour >= 14:
                    # 收盤後
                    lines.append("（今日收盤價）")
                else:
                    # 盤前或週末
                    lines.append("（尚未開盤，以上為昨日收盤價）")
        elif change and change > 0:
            lines.append("今天有漲喔！")
        elif change and change < 0:
            lines.append("今天有跌，別擔心！")
        else:
            lines.append("今天持平。")

        return "\n".join(lines) + _get_disclaimer(stock_info)

    elif query_type == "buy_analysis":
        prev_close = stock_info.get("prev_close")
        lines = [
            f"📊 {name}（{code}）買賣參考",
            f"現價：{price_str} 元",
            f"漲跌：{change_str} {pct_str}",
        ]
        if prev_close:
            lines.append(f"昨收：{prev_close:.2f} 元")
        if change_pct is not None:
            if change_pct > 3:
                lines.append("⚠️ 今天漲較多，可等回檔再買。")
            elif change_pct < -3:
                lines.append("💡 今天跌較多，留意低點機會。")
            else:
                lines.append("目前股價變動不大。")
        lines.append("投資有風險，請謹慎！")
        return "\n".join(lines) + _get_disclaimer(stock_info)

    else:
        return f"📈 {name}（{code}）\n股價：{price_str} 元  漲跌：{change_str} {pct_str}" + _get_disclaimer(stock_info)


def _format_with_history(stock_info: dict, history: dict, rsi_data: Optional[dict] = None) -> str:
    """結合歷史資料的買賣分析（不使用 AI），加入 RSI 解讀。"""
    name = stock_info.get("name", stock_info.get("code", ""))
    code = _clean_code(stock_info.get("code", ""))
    price = stock_info.get("price")
    change = stock_info.get("change")
    change_pct = stock_info.get("change_percent")
    avg_30d = history.get("avg_price")

    price_str = f"{price:.2f}" if price else "－"
    change_str = _format_change_arrow(change)
    pct_str = _format_change_pct(change_pct)

    lines = [
        f"📊 {name}（{code}）買賣參考",
        f"現價：{price_str} 元 {change_str} {pct_str}",
    ]

    if avg_30d and price:
        lines.append(f"近30天均價：{avg_30d:.2f} 元")
        diff_pct = (price - avg_30d) / avg_30d * 100
        if diff_pct < -5:
            lines.append("💡 現在比均價便宜，可考慮！")
        elif diff_pct > 5:
            lines.append("⚠️ 現在比均價貴，要考慮清楚。")
        else:
            lines.append("目前股價在合理範圍內。")
    else:
        lines.append("無法取得均價資料。")

    # RSI 解讀
    if rsi_data and rsi_data.get("success"):
        signal = rsi_data.get("signal", "")
        rsi_val = rsi_data.get("rsi")
        signal_emoji = {
            "超賣": "🟢", "偏弱": "🔵", "中性": "⚪",
            "偏強": "🟡", "超買": "🔴"
        }.get(signal, "")
        if rsi_val is not None:
            lines.append(f"{signal_emoji} RSI {rsi_val}（{signal}）")
            lines.append(rsi_data.get("description", ""))

    lines.append("投資有風險，請謹慎！")
    return "\n".join(lines) + _get_disclaimer(stock_info)


def generate_elder_friendly_analysis(
    stock_info: dict,
    history: Optional[dict],
    query_type: str,
    rsi_data: Optional[dict] = None,
) -> str:
    """
    格式化股票資訊，直接用固定格式輸出。
    buy_analysis 時帶入 rsi_data 可顯示 RSI 解讀。
    """
    if query_type == "buy_analysis" and history and history.get("success"):
        return _format_with_history(stock_info, history, rsi_data)
    return format_simple_response(stock_info, query_type, history)
