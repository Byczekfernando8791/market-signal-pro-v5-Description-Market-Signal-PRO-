import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go

st.set_page_config(
    page_title="Market Signal PRO V5",
    page_icon="📊",
    layout="wide"
)

st.title("📊 MARKET SIGNAL PRO V5")
st.caption("CRYPTO EDITION")

coins = {
    "Bitcoin": "BTC-USD",
    "Ethereum": "ETH-USD",
    "Solana": "SOL-USD",
    "XRP": "XRP-USD",
    "BNB": "BNB-USD",
    "Cardano": "ADA-USD",
    "Dogecoin": "DOGE-USD"
}

coin = st.selectbox("Wybierz kryptowalutę", list(coins))
interval = st.selectbox("Interwał", ["15m", "1h", "1d"], index=1)

if st.button("🔄 Odśwież analizę"):
    st.rerun()

period = "1y" if interval == "1d" else "60d"

df = yf.download(
    coins[coin],
    period=period,
    interval=interval,
    progress=False,
    auto_adjust=True
)

if isinstance(df.columns, pd.MultiIndex):
    df.columns = df.columns.get_level_values(0)

if len(df) < 200:
    st.error("Za mało danych. Spróbuj później.")
    st.stop()

c = df["Close"]
h = df["High"]
l = df["Low"]

df["EMA20"] = c.ewm(span=20, adjust=False).mean()
df["EMA50"] = c.ewm(span=50, adjust=False).mean()
df["EMA200"] = c.ewm(span=200, adjust=False).mean()

delta = c.diff()
gain = delta.clip(lower=0).ewm(alpha=1/14, adjust=False).mean()
loss = (-delta.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
df["RSI"] = 100 - 100 / (1 + gain / loss)

df["MACD"] = (
    c.ewm(span=12, adjust=False).mean()
    - c.ewm(span=26, adjust=False).mean()
)

df["Signal"] = df["MACD"].ewm(span=9, adjust=False).mean()

tr = pd.concat([
    h-l,
    (h-c.shift()).abs(),
    (l-c.shift()).abs()
], axis=1).max(axis=1)

atr = tr.ewm(alpha=1/14, adjust=False).mean()

up = h.diff()
down = -l.diff()

plus = pd.Series(
    np.where((up > down) & (up > 0), up, 0),
    index=df.index
)

minus = pd.Series(
    np.where((down > up) & (down > 0), down, 0),
    index=df.index
)

pdi = 100 * plus.ewm(alpha=1/14, adjust=False).mean() / atr
mdi = 100 * minus.ewm(alpha=1/14, adjust=False).mean() / atr

dx = 100 * (pdi-mdi).abs() / (pdi+mdi).replace(0, np.nan)
df["ADX"] = dx.ewm(alpha=1/14, adjust=False).mean()

x = df.iloc[-1]
price = float(x["Close"])
rsi = float(x["RSI"])
adx = float(x["ADX"])

score = 0

score += 1 if price > x["EMA20"] else -1
score += 1 if price > x["EMA50"] else -1
score += 1 if price > x["EMA200"] else -1
score += 1 if x["MACD"] > x["Signal"] else -1

if 50 < rsi < 70:
    score += 1
elif 30 < rsi < 50:
    score -= 1

st.metric("Aktualna cena USD", f"${price:,.4f}")

if score >= 3:
    st.success("🟢 SYGNAŁ WZROSTOWY")
elif score <= -3:
    st.error("🔴 SYGNAŁ SPADKOWY")
else:
    st.warning("🟡 SYGNAŁ NEUTRALNY")

st.write(f"Punktacja trendu: {score:+d} / 5")

a, b = st.columns(2)
a.metric("RSI", f"{rsi:.2f}")
b.metric("ADX", f"{adx:.2f}")

if adx >= 25:
    st.info("Silniejszy trend")
else:
    st.info("Słaby trend lub konsolidacja")

if rsi > 70:
    st.warning("RSI: rynek wykupiony")
elif rsi < 30:
    st.warning("RSI: rynek wyprzedany")

st.subheader("Poziomy techniczne")

support = df["Low"].iloc[-21:-1].min()
resistance = df["High"].iloc[-21:-1].max()

a, b = st.columns(2)
a.metric("Wsparcie", f"${support:,.4f}")
b.metric("Opór", f"${resistance:,.4f}")

st.subheader("Wykres rynku")

d = df.tail(100)

fig = go.Figure()

fig.add_trace(go.Candlestick(
    x=d.index,
    open=d["Open"],
    high=d["High"],
    low=d["Low"],
    close=d["Close"],
    name=coin
))

for name, color in [
    ("EMA20", "yellow"),
    ("EMA50", "orange"),
    ("EMA200", "blue")
]:
    fig.add_trace(go.Scatter(
        x=d.index,
        y=d[name],
        name=name,
        line=dict(color=color)
    ))

fig.update_layout(
    template="plotly_dark",
    xaxis_rangeslider_visible=False,
    height=450
)

st.plotly_chart(fig, use_container_width=True)

st.subheader("MACD")
st.line_chart(df[["MACD", "Signal"]].tail(100))

st.subheader("RSI")
st.line_chart(df["RSI"].tail(100))

st.subheader("🌍 Wiadomości rynkowe")

try:
    news = yf.Ticker(coins[coin]).news
    for item in news[:8]:
        content = item.get("content", item)
        title = content.get("title", "")
        url = content.get("canonicalUrl") or {}
        link = url.get("url") or item.get("link")

        if title:
            st.write(title)
            if link:
                st.markdown(f"[Czytaj więcej]({link})")
except Exception:
    st.info("Wiadomości chwilowo niedostępne.")

st.caption(
    "Dane Yahoo Finance mogą być opóźnione. "
    "Sygnały techniczne nie gwarantują zysku."
)
