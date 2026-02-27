from datetime import datetime

import requests
from flask import Flask, render_template_string, request

app = Flask(__name__)

HTML = """
<!doctype html>
<html>
<head>
  <meta charset=\"utf-8\" />
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\" />
  <title>Stock Trend Dashboard</title>
  <script src=\"https://cdn.jsdelivr.net/npm/chart.js\"></script>
  <style>
    :root {
      --bg: #f4f6fb;
      --card: #ffffff;
      --ink: #0f172a;
      --muted: #475569;
      --up: #0f766e;
      --down: #b91c1c;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: "Segoe UI", Tahoma, Geneva, Verdana, sans-serif;
      color: var(--ink);
      background: radial-gradient(circle at top right, #dbeafe, var(--bg) 45%);
    }
    .wrap { max-width: 1150px; margin: 20px auto 36px; padding: 0 16px; }
    .card { background: var(--card); border-radius: 14px; padding: 16px; box-shadow: 0 8px 24px rgba(15,23,42,.08); margin-bottom: 14px; }
    h1 { margin: 0 0 6px; }
    .muted { color: var(--muted); font-size: 14px; }
    form { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; }
    input, select, button { padding: 9px 11px; border: 1px solid #cbd5e1; border-radius: 9px; font-size: 14px; }
    button { border: 0; background: #1d4ed8; color: #fff; cursor: pointer; }
    .grid { display: grid; grid-template-columns: repeat(5, 1fr); gap: 10px; }
    .kpi { background: #f8fafc; border-radius: 10px; padding: 12px; }
    .kpi .label { color: var(--muted); font-size: 12px; margin-bottom: 3px; }
    .kpi .value { font-size: 22px; font-weight: 700; }
    .up { color: var(--up); }
    .down { color: var(--down); }
    .chart-wrap { height: 360px; }
    table { width: 100%; border-collapse: collapse; }
    th, td { padding: 8px; border-bottom: 1px solid #e2e8f0; text-align: right; }
    th:first-child, td:first-child { text-align: left; }
    @media (max-width: 980px) {
      .grid { grid-template-columns: repeat(2, 1fr); }
      .chart-wrap { height: 300px; }
    }
  </style>
</head>
<body>
  <div class=\"wrap\">
    <div class=\"card\">
      <h1>Stock Trend Dashboard</h1>
      <div class=\"muted\">Input stock code (e.g. TSLA / AAPL / NVDA), with indicators and K-line periods.</div>
    </div>

    <div class=\"card\">
      <form method=\"get\">
        <label>Stock</label>
        <input name=\"s\" value=\"{{ symbol }}\" placeholder=\"TSLA\" />
        <label>K-Line</label>
        <select name=\"k\">
          <option value=\"D\" {% if kline=='D' %}selected{% endif %}>日K</option>
          <option value=\"W\" {% if kline=='W' %}selected{% endif %}>Week K</option>
          <option value=\"Y\" {% if kline=='Y' %}selected{% endif %}>年K</option>
        </select>
        <label>Forecast days</label>
        <input name=\"h\" type=\"number\" min=\"1\" max=\"15\" value=\"{{ horizon }}\" />
        <button type=\"submit\">Update</button>
      </form>
    </div>

    <div class=\"card grid\">
      <div class=\"kpi\"><div class=\"label\">Latest Close</div><div class=\"value\">${{ latest }}</div></div>
      <div class=\"kpi\"><div class=\"label\">Predicted (+{{ horizon }}d)</div><div class=\"value\">${{ predicted }}</div></div>
      <div class=\"kpi\"><div class=\"label\">Predicted Change</div><div class=\"value {{ pct_class }}\">{{ predicted_pct }}%</div></div>
      <div class=\"kpi\"><div class=\"label\">RSI(14)</div><div class=\"value\">{{ rsi14 }}</div></div>
      <div class=\"kpi\"><div class=\"label\">Signal</div><div class=\"value {{ trend_class }}\" style=\"font-size:18px\">{{ trend_signal }}</div></div>
    </div>

    <div class=\"card\">
      <div class=\"chart-wrap\"><canvas id=\"trendChart\"></canvas></div>
    </div>

    <div class=\"card\">
      <h3 style=\"margin-top:0\">Recent {{ kline_name }} Bars</h3>
      <table>
        <thead><tr><th>Date</th><th>Open</th><th>High</th><th>Low</th><th>Close</th><th>Change%</th></tr></thead>
        <tbody>
          {% for row in rows %}
          <tr>
            <td>{{ row.date }}</td>
            <td>{{ row.open }}</td>
            <td>{{ row.high }}</td>
            <td>{{ row.low }}</td>
            <td>{{ row.close }}</td>
            <td class=\"{{ row.pct_class }}\">{{ row.pct }}</td>
          </tr>
          {% endfor %}
        </tbody>
      </table>
    </div>
  </div>

  <script>
    const labels = {{ chart_labels | tojson }};
    const closes = {{ chart_close | tojson }};
    const sma20 = {{ chart_sma20 | tojson }};
    const ema20 = {{ chart_ema20 | tojson }};

    const ctx = document.getElementById('trendChart');
    new Chart(ctx, {
      type: 'line',
      data: {
        labels,
        datasets: [
          { label: 'Close', data: closes, borderColor: '#2563eb', borderWidth: 2, tension: 0.25, pointRadius: 0 },
          { label: 'SMA20', data: sma20, borderColor: '#0f766e', borderWidth: 2, tension: 0.2, pointRadius: 0 },
          { label: 'EMA20', data: ema20, borderColor: '#b45309', borderWidth: 2, tension: 0.2, pointRadius: 0 }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          x: { ticks: { maxTicksLimit: 8 } },
          y: { ticks: { callback: (v) => '$' + v } }
        }
      }
    });
  </script>
</body>
</html>
"""


def normalize_symbol(symbol):
    s = (symbol or "TSLA").strip().upper()
    if not s:
        s = "TSLA"
    if "." in s:
        return s.lower()
    return f"{s.lower()}.us"


def fetch_history(symbol):
    stooq_symbol = normalize_symbol(symbol)
    url = f"https://stooq.com/q/d/l/?s={stooq_symbol}&i=d"
    r = requests.get(url, timeout=20)
    r.raise_for_status()
    lines = r.text.strip().splitlines()
    data = []
    for line in lines[1:]:
        parts = line.split(",")
        if len(parts) < 5:
            continue
        try:
            d = datetime.strptime(parts[0], "%Y-%m-%d").date().isoformat()
            o = float(parts[1])
            h = float(parts[2])
            l = float(parts[3])
            c = float(parts[4])
            data.append({"date": d, "open": o, "high": h, "low": l, "close": c})
        except Exception:
            continue
    return data


def aggregate_bars(data, mode):
    if mode == "D":
        return data
    grouped = {}
    for row in data:
        d = datetime.strptime(row["date"], "%Y-%m-%d")
        if mode == "W":
            y, w, _ = d.isocalendar()
            key = f"{y}-W{w:02d}"
        else:
            key = f"{d.year}"
        grouped.setdefault(key, []).append(row)

    out = []
    for key in sorted(grouped.keys()):
        items = grouped[key]
        out.append(
            {
                "date": key,
                "open": items[0]["open"],
                "high": max(x["high"] for x in items),
                "low": min(x["low"] for x in items),
                "close": items[-1]["close"],
            }
        )
    return out


def sma(values, period):
    out = []
    for i in range(len(values)):
        if i + 1 < period:
            out.append(None)
        else:
            chunk = values[i - period + 1 : i + 1]
            out.append(round(sum(chunk) / period, 2))
    return out


def ema(values, period):
    out = []
    k = 2 / (period + 1)
    ema_prev = None
    for v in values:
        if ema_prev is None:
            ema_prev = v
        else:
            ema_prev = (v * k) + (ema_prev * (1 - k))
        out.append(round(ema_prev, 2))
    return out


def rsi(values, period=14):
    if len(values) < period + 1:
        return None
    gains = []
    losses = []
    for i in range(1, period + 1):
        delta = values[-i] - values[-i - 1]
        if delta >= 0:
            gains.append(delta)
            losses.append(0)
        else:
            gains.append(0)
            losses.append(abs(delta))
    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return round(100 - (100 / (1 + rs)), 2)


def predict_price(closes, horizon):
    if len(closes) < 21:
        return closes[-1]
    avg20 = sum(closes[-20:]) / 20
    momentum = (closes[-1] - closes[-20]) / 20
    pred = avg20 + momentum * horizon
    return max(pred, 0.01)


def trend_signal(closes):
    if len(closes) < 20:
        return "SIDEWAYS", "up"
    base = closes[-20]
    pct = ((closes[-1] - base) / base) * 100 if base else 0
    if pct > 3:
        return "UPTREND", "up"
    if pct < -3:
        return "DOWNTREND", "down"
    return "SIDEWAYS", "up"


@app.route("/")
def home():
    symbol = request.args.get("s", "TSLA").strip().upper() or "TSLA"
    kline = request.args.get("k", "D").upper()
    if kline not in {"D", "W", "Y"}:
        kline = "D"

    try:
        horizon = max(1, min(15, int(request.args.get("h", "1"))))
    except ValueError:
        horizon = 1

    raw_data = fetch_history(symbol)
    if not raw_data:
        return f"No data for symbol {symbol}. Try TSLA / AAPL / NVDA"

    bars = aggregate_bars(raw_data, kline)
    closes = [x["close"] for x in bars]
    latest = closes[-1]
    predicted = predict_price(closes, horizon)
    pred_pct = ((predicted - latest) / latest) * 100 if latest else 0
    pct_class = "up" if pred_pct >= 0 else "down"

    signal, trend_class = trend_signal(closes)
    rsi14 = rsi(closes, 14)

    chart_data = bars[-120:]
    chart_labels = [x["date"] for x in chart_data]
    chart_close = [round(x["close"], 2) for x in chart_data]
    chart_sma20 = sma(chart_close, 20)
    chart_ema20 = ema(chart_close, 20)

    rows = []
    prev_close = None
    for x in reversed(bars[-20:]):
        if prev_close is None:
            pct = "-"
            pclass = "up"
        else:
            change_pct = ((x["close"] - prev_close) / prev_close) * 100 if prev_close else 0
            pct = f"{change_pct:.2f}%"
            pclass = "up" if change_pct >= 0 else "down"
        rows.append(
            {
                "date": x["date"],
                "open": f"{x['open']:.2f}",
                "high": f"{x['high']:.2f}",
                "low": f"{x['low']:.2f}",
                "close": f"{x['close']:.2f}",
                "pct": pct,
                "pct_class": pclass,
            }
        )
        prev_close = x["close"]

    kline_name = {"D": "Daily", "W": "Weekly", "Y": "Yearly"}[kline]

    return render_template_string(
        HTML,
        symbol=symbol,
        kline=kline,
        kline_name=kline_name,
        horizon=horizon,
        latest=f"{latest:.2f}",
        predicted=f"{predicted:.2f}",
        predicted_pct=f"{pred_pct:.2f}",
        pct_class=pct_class,
        rsi14=(f"{rsi14:.2f}" if rsi14 is not None else "N/A"),
        trend_signal=signal,
        trend_class=trend_class,
        rows=rows,
        chart_labels=chart_labels,
        chart_close=chart_close,
        chart_sma20=chart_sma20,
        chart_ema20=chart_ema20,
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8501, debug=False)
