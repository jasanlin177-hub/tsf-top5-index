import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import os
import hmac
import base64
from datetime import datetime
from core.engine import IndexEngine
from core.benchmark import load_benchmark

# ==========================================
# 1. 頁面基礎設定
# ==========================================
st.set_page_config(
    page_title="TSF-Top5 Index | 台股基金五虎將指數",
    page_icon="🐯",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# ==========================================
# Google Analytics 4 追蹤碼
# ==========================================
GA_ID = "G-36YR5QNQ2K"
st.markdown(f"""
<script async src="https://www.googletagmanager.com/gtag/js?id={GA_ID}"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){{dataLayer.push(arguments);}}
  gtag('js', new Date());
  gtag('config', '{GA_ID}', {{
    page_title: 'TSF-Top5 Index',
    page_path: '/'
  }});
</script>
""", unsafe_allow_html=True)

# ── 五虎將色系（對應 LOGO 彩虹條紋）──
FUND_COLORS = [
    "#FF6B35",  # 1 橙 — 統一奔騰
    "#3498DB",  # 2 藍 — 安聯台灣科技
    "#2ECC71",  # 3 綠 — 路博邁台灣5G
    "#E74C3C",  # 4 紅 — 野村鴻運
    "#9B59B6",  # 5 紫 — 野村台灣運籌
]
GOLD    = "#FFD700"
BG_MAIN = "#0A0E1A"
BG_CARD = "#141827"

# ==========================================
# 2. CSS 全域樣式
# ==========================================
st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@700;900&family=Noto+Sans+TC:wght@400;700;900&display=swap');

/* ─── 全域背景 ─── */
.stApp {{ background-color: {BG_MAIN}; font-family: 'Noto Sans TC', sans-serif; }}
#MainMenu, footer, header {{ visibility: hidden; }}
.block-container {{ padding-top: 0 !important; }}

/* ─── 頁首橫幅 ─── */
.tsf-header {{
    background: linear-gradient(135deg, #0A0E1A 0%, #12192D 60%, #0A0E1A 100%);
    border-bottom: 3px solid transparent;
    border-image: linear-gradient(90deg, #FF6B35, #FFD700, #2ECC71, #3498DB, #9B59B6) 1;
    padding: 20px 32px 18px;
    display: flex;
    align-items: center;
    gap: 24px;
    margin-bottom: 0;
}}
/* 標題文字容器 — 允許收縮，避免文字被擠成直排 */
.tsf-header-text {{
    flex: 1 1 auto;
    min-width: 0;
}}
/* LOGO 外層容器 — 白底圓角 */
.tsf-logo-wrap {{
    background: #FFFFFF;
    padding: 8px 16px;
    border-radius: 14px;
    flex-shrink: 0;
    display: flex;
    align-items: center;
}}
.tsf-logo-wrap img {{
    height: 130px;
    object-fit: contain;
    display: block;
}}
.tsf-header-logo-placeholder {{
    width: 88px;
    height: 88px;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 3.5rem;
    filter: drop-shadow(0 0 8px rgba(255,215,0,0.4));
}}
.tsf-header-text h1 {{
    font-family: 'Orbitron', 'Noto Sans TC', sans-serif !important;
    font-size: 2.1rem !important;
    font-weight: 900 !important;
    background: linear-gradient(90deg, #FFD700 0%, #FF8C00 50%, #FF6B35 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
    margin: 0 0 4px !important;
    line-height: 1.15 !important;
    text-shadow: none;
}}
.tsf-header-text p {{
    color: #8899BB;
    font-size: 0.95rem;
    margin: 0;
    letter-spacing: 2px;
}}
.tsf-header-right {{
    margin-left: auto;
    text-align: right;
}}
.tsf-header-right .updated-label {{
    color: #556080;
    font-size: 0.75rem;
    letter-spacing: 1px;
    text-transform: uppercase;
}}
.tsf-header-right .updated-date {{
    color: {GOLD};
    font-family: 'Orbitron', monospace;
    font-size: 1rem;
    font-weight: 700;
}}
.tsf-hits {{
    margin-top: 10px;
    display: flex;
    justify-content: flex-end;
}}
.tsf-hits img {{
    height: 22px;
    border-radius: 4px;
    opacity: 0.85;
    transition: opacity 0.2s;
}}
.tsf-hits img:hover {{ opacity: 1; }}

/* ─── 手機版 RWD（窄螢幕改為置中堆疊）─── */
@media (max-width: 640px) {{
    .tsf-header {{
        flex-direction: column;
        align-items: center;
        text-align: center;
        gap: 14px;
        padding: 16px 16px 14px;
    }}
    .tsf-logo-wrap {{
        padding: 6px 12px;
    }}
    .tsf-logo-wrap img {{
        height: 88px;       /* 手機版 LOGO 縮小 */
    }}
    .tsf-header-text h1 {{
        font-size: 1.6rem !important;
    }}
    .tsf-header-text p {{
        font-size: 0.8rem;
        letter-spacing: 1px;
    }}
    .tsf-header-right {{
        margin-left: 0;     /* 取消推到右側，改置中 */
        text-align: center;
    }}
    .tsf-hits {{
        justify-content: center;
    }}
}}

/* ─── 彩虹分隔線 ─── */
.rainbow-hr {{
    height: 3px;
    background: linear-gradient(90deg, #FF6B35, #FFD700, #2ECC71, #3498DB, #9B59B6);
    border: none;
    border-radius: 2px;
    margin: 0 0 28px;
}}

/* ─── 區塊標題 ─── */
.section-title {{
    display: flex;
    align-items: center;
    gap: 12px;
    margin: 28px 0 16px;
}}
.section-icon {{ font-size: 1.4rem; }}
.section-title h2 {{
    font-size: 1.2rem !important;
    font-weight: 700 !important;
    color: #FFFFFF !important;
    margin: 0 !important;
    letter-spacing: 1px;
    text-shadow: none !important;
}}
.section-line {{
    flex: 1;
    height: 1px;
    background: linear-gradient(90deg, #2A3050 0%, transparent 100%);
}}

/* ─── 指標卡片 ─── */
.metric-card {{
    background: {BG_CARD};
    border-radius: 16px;
    padding: 22px 24px 18px;
    border: 1px solid #1E2840;
    box-shadow: 0 4px 20px rgba(0,0,0,0.5);
    position: relative;
    overflow: hidden;
    height: 140px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    transition: box-shadow 0.2s, transform 0.2s;
}}
.metric-card:hover {{
    transform: translateY(-3px);
    box-shadow: 0 8px 32px rgba(0,0,0,0.7);
}}
.metric-card::before {{
    content: '';
    position: absolute;
    top: 0; left: 0; right: 0;
    height: 3px;
    border-radius: 16px 16px 0 0;
}}
.metric-card::after {{
    content: '';
    position: absolute;
    right: -20px; top: -20px;
    width: 100px; height: 100px;
    border-radius: 50%;
    opacity: 0.04;
}}
.card-gold::before   {{ background: linear-gradient(90deg, #FFD700, #FF8C00); }}
.card-gold::after    {{ background: #FFD700; }}
.card-red::before    {{ background: linear-gradient(90deg, #FF4B4B, #FF6B35); }}
.card-red::after     {{ background: #FF4B4B; }}
.card-white::before  {{ background: linear-gradient(90deg, #FFFFFF, #8899BB); }}
.card-white::after   {{ background: #FFFFFF; }}
.card-green::before  {{ background: linear-gradient(90deg, #00C853, #2ECC71); }}
.card-green::after   {{ background: #00C853; }}

.metric-label {{
    color: #6677AA;
    font-size: 0.78rem;
    font-weight: 600;
    letter-spacing: 1.8px;
    text-transform: uppercase;
}}
.metric-value {{
    font-family: 'Orbitron', monospace;
    font-size: 2.4rem;
    font-weight: 700;
    line-height: 1;
    margin: 8px 0 6px;
}}
.metric-badge {{
    display: inline-block;
    padding: 3px 10px;
    border-radius: 20px;
    font-size: 0.8rem;
    font-weight: 700;
    margin-right: 4px;
}}
.badge-up   {{ background: rgba(255,75,75,0.15);  color: #FF4B4B; }}
.badge-down {{ background: rgba(0,200,83,0.15);   color: #00C853; }}
.badge-neu  {{ background: rgba(255,215,0,0.12);  color: #FFD700; }}

/* ─── 成分基金列 ─── */
.fund-row {{
    background: {BG_CARD};
    border-radius: 14px;
    padding: 14px 20px;
    margin-bottom: 10px;
    display: grid;
    grid-template-columns: 48px 1fr 120px 120px 70px;
    align-items: center;
    border: 1px solid #1E2840;
    border-left: 4px solid var(--fund-color);
    transition: background 0.18s, box-shadow 0.18s;
}}
.fund-row:hover {{
    background: #1A2035;
    box-shadow: 0 4px 20px rgba(0,0,0,0.5);
}}
.fund-rank {{
    width: 34px;
    height: 34px;
    border-radius: 50%;
    background: var(--fund-color);
    color: #000;
    font-weight: 900;
    font-size: 0.9rem;
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 0 10px color-mix(in srgb, var(--fund-color) 60%, transparent);
}}
.fund-name {{
    color: #FFFFFF;
    font-weight: 700;
    font-size: 1rem;
    padding-right: 12px;
}}
.fund-nav {{
    color: #DDEEFF;
    font-family: 'Orbitron', monospace;
    font-size: 1rem;
    font-weight: 600;
    text-align: right;
    padding-right: 16px;
}}
.fund-pct {{
    font-weight: 700;
    font-size: 0.95rem;
    text-align: right;
    padding-right: 16px;
}}
.fund-pct.up   {{ color: #FF4B4B; }}
.fund-pct.down {{ color: #00C853; }}
.fund-pct.neu  {{ color: #8899BB; }}
.fund-weight {{
    background: rgba(255,215,0,0.1);
    color: {GOLD};
    border-radius: 20px;
    padding: 4px 0;
    font-size: 0.85rem;
    font-weight: 700;
    text-align: center;
    border: 1px solid rgba(255,215,0,0.2);
}}

/* ─── 表格欄位標頭 ─── */
.fund-header {{
    display: grid;
    grid-template-columns: 48px 1fr 120px 120px 70px;
    align-items: center;
    padding: 8px 20px 12px;
    color: #556080;
    font-size: 0.75rem;
    font-weight: 600;
    letter-spacing: 1.5px;
    text-transform: uppercase;
}}
.fund-header span:nth-child(n+3) {{ text-align: right; padding-right: 16px; }}
.fund-header span:last-child     {{ text-align: center; padding-right: 0; }}

/* ─── 下載按鈕 ─── */
div.stDownloadButton > button {{
    background: linear-gradient(135deg, {GOLD}, #FF8C00) !important;
    color: #000 !important;
    font-weight: 700 !important;
    border: none !important;
    padding: 12px 28px !important;
    font-size: 15px !important;
    border-radius: 10px !important;
    box-shadow: 0 4px 16px rgba(255,215,0,0.25) !important;
    transition: box-shadow 0.2s, transform 0.15s !important;
}}
div.stDownloadButton > button:hover {{
    box-shadow: 0 6px 24px rgba(255,215,0,0.45) !important;
    transform: translateY(-1px) !important;
}}

/* ─── 其他覆寫 ─── */
h1, h2, h3 {{
    color: #FFFFFF !important;
    font-weight: 800 !important;
    text-shadow: none !important;
}}
p {{ color: #AAAAAA; }}
.stProgress > div > div > div > div {{ background: linear-gradient(90deg, {GOLD}, #FF8C00); }}
</style>
""", unsafe_allow_html=True)

# ==========================================
# 3. 輔助函式
# ==========================================
def get_logo_b64():
    """嘗試多個常見路徑讀取 LOGO"""
    for path in ["logo.png", "assets/logo.png", "static/logo.png", "images/logo.png"]:
        if os.path.exists(path):
            with open(path, "rb") as f:
                return base64.b64encode(f.read()).decode()
    return None

def section_header(icon: str, title: str):
    st.markdown(f"""
    <div class="section-title">
        <span class="section-icon">{icon}</span>
        <h2>{title}</h2>
        <div class="section-line"></div>
    </div>""", unsafe_allow_html=True)

def delta_badge(val: float, suffix: str = "", show_sign: bool = True) -> str:
    cls    = "up" if val >= 0 else "down"
    symbol = "▲" if val >= 0 else "▼"
    sign   = ("+" if val >= 0 else "") if show_sign else ""
    return f'<span class="metric-badge badge-{cls}">{symbol} {abs(val):.2f}{suffix}</span>'

def plot_chart(df: pd.DataFrame, bench: pd.DataFrame = None) -> go.Figure:
    fig = go.Figure()
    # 基準線（0050／大盤）先畫，讓 TSF 疊在最上層
    if bench is not None and not bench.empty:
        b = bench.copy()
        b['Date'] = pd.to_datetime(b['date'].astype(str), format='%Y%m%d')
        for col, name, color in (('etf0050', '0050 (含息)', '#5BA3E8'),
                                 ('taiex', '大盤報酬指數', '#AAB4CC')):
            s = pd.to_numeric(b[col], errors='coerce')
            base = s.dropna().iloc[0] if s.notna().any() else None
            if base:
                fig.add_trace(go.Scatter(
                    x=b['Date'], y=s / base * 100, mode='lines', name=name,
                    line=dict(color=color, width=1.6),
                    hovertemplate='<b>%{x|%Y-%m-%d}</b><br>' + name + ': %{y:.2f}<extra></extra>'
                ))
    fig.add_trace(go.Scatter(
        x=df['Date'], y=df['Value'],
        mode='lines',
        name='TSF-Top5',
        line=dict(color=GOLD, width=2.5),
        fill='tozeroy',
        fillcolor='rgba(255,215,0,0.05)',
        hovertemplate='<b>%{x|%Y-%m-%d}</b><br>指數: %{y:.2f}<extra></extra>'
    ))
    # 基準線 100
    fig.add_hline(
        y=100,
        line_dash="dot",
        line_color="rgba(255,255,255,0.15)",
        line_width=1,
        annotation_text="基期 100",
        annotation_font_color="rgba(255,255,255,0.3)"
    )
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        height=420,
        margin=dict(l=8, r=8, t=16, b=8),
        xaxis=dict(gridcolor='#1A2440', color='#6677AA', showline=False),
        yaxis=dict(gridcolor='#1A2440', color='#6677AA', showline=False),
        showlegend=(bench is not None and not bench.empty),
        legend=dict(orientation='h', yanchor='bottom', y=1.0, xanchor='left', x=0,
                    font=dict(color='#8899BB', size=12), bgcolor='rgba(0,0,0,0)'),
        hovermode='x unified',
        hoverlabel=dict(bgcolor='#141827', font_size=13)
    )
    return fig

# ==========================================
# 4. 資料計算
# ==========================================
engine = IndexEngine()

try:
    df_hist = engine.get_history()
    if not df_hist.empty:
        df_hist = df_hist.rename(columns={'date': 'Date', 'index_value': 'Value'})
        df_hist['Date'] = pd.to_datetime(df_hist['Date'].astype(str), format='%Y%m%d')
        latest_val        = df_hist.iloc[-1]['Value']
        last_updated_date = df_hist.iloc[-1]['Date'].strftime('%Y/%m/%d')
        delta_val         = latest_val - df_hist.iloc[-2]['Value'] if len(df_hist) >= 2 else 0.0
        delta_pct         = (delta_val / (latest_val - delta_val)) * 100 if (latest_val - delta_val) != 0 else 0.0
        # 今年以來：以前一年最後一筆為基準；沒有前一年資料時用歷史第一筆
        prev_years        = df_hist[df_hist['Date'].dt.year < df_hist.iloc[-1]['Date'].year]
        start_val         = (prev_years.iloc[-1] if not prev_years.empty else df_hist.iloc[0])['Value']
        ytd_val           = (latest_val - start_val) / start_val * 100
        roll_max          = df_hist['Value'].cummax()
        mdd_val           = ((df_hist['Value'] - roll_max) / roll_max).min() * 100
        df_hist['daily_ret'] = df_hist['Value'].pct_change()
        sharpe_val = (
            (df_hist['daily_ret'].mean() / df_hist['daily_ret'].std()) * (252 ** 0.5)
            if df_hist['daily_ret'].std() != 0 else 0.0
        )
    else:
        latest_val = delta_val = delta_pct = ytd_val = mdd_val = sharpe_val = 0.0
        last_updated_date = "尚無資料"
        df_hist = pd.DataFrame()
except Exception as e:
    st.error(f"運算錯誤：{e}")
    latest_val = delta_val = delta_pct = ytd_val = mdd_val = sharpe_val = 0.0
    last_updated_date = "N/A"
    df_hist = pd.DataFrame()

# ==========================================
# 5. 頁首
# ==========================================
logo_b64  = get_logo_b64()
logo_html = (
    f'<div class="tsf-logo-wrap"><img src="data:image/png;base64,{logo_b64}" /></div>'
    if logo_b64
    else '<div class="tsf-header-logo-placeholder">🐯</div>'
)

st.markdown(f"""
<div class="tsf-header">
    {logo_html}
    <div class="tsf-header-text">
        <h1>TSF-Top5 Index</h1>
        <p>台股基金五虎將指數 ｜ 鎖定最強攻擊手 · 追求極致超額報酬</p>
    </div>
    <div class="tsf-header-right">
        <div class="updated-label">最後更新</div>
        <div class="updated-date">{last_updated_date}</div>
        <div class="tsf-hits">
            <img src="https://hits.sh/tsf-top5-index-k5yfhkjzsgzmuma2sd8a9g.streamlit.app.svg?label=%E8%A8%AA%E5%AE%A2%E6%95%B8&color=FFD700&labelColor=141827&style=flat-square"
                 alt="訪客數" title="累計訪客數" />
        </div>
    </div>
</div>
<div class="rainbow-hr"></div>
""", unsafe_allow_html=True)

# ==========================================
# 6. 指標看板
# ==========================================
section_header("📊", "即時指數看板")

c1, c2, c3, c4 = st.columns(4)

with c1:
    st.markdown(f"""
    <div class="metric-card card-gold">
        <div class="metric-label">指數點位</div>
        <div class="metric-value" style="color:{GOLD}">{latest_val:.2f}</div>
        <div>
            {delta_badge(delta_val)}
            {delta_badge(delta_pct, '%')}
        </div>
    </div>""", unsafe_allow_html=True)

with c2:
    color_ytd = "#FF4B4B" if ytd_val >= 0 else "#00C853"
    st.markdown(f"""
    <div class="metric-card card-red">
        <div class="metric-label">今年以來 (YTD)</div>
        <div class="metric-value" style="color:{color_ytd}">{"+" if ytd_val >= 0 else ""}{ytd_val:.2f}%</div>
        <div>{delta_badge(ytd_val, '%')}</div>
    </div>""", unsafe_allow_html=True)

with c3:
    st.markdown(f"""
    <div class="metric-card card-white">
        <div class="metric-label">夏普值 (Sharpe)</div>
        <div class="metric-value" style="color:#FFFFFF">{sharpe_val:.2f}</div>
        <div><span class="metric-badge badge-neu">年化風險調整</span></div>
    </div>""", unsafe_allow_html=True)

with c4:
    st.markdown(f"""
    <div class="metric-card card-green">
        <div class="metric-label">最大回撤 (MDD)</div>
        <div class="metric-value" style="color:#00C853">{mdd_val:.2f}%</div>
        <div>{delta_badge(mdd_val, '%')}</div>
    </div>""", unsafe_allow_html=True)

# Streamlit 需要佔位符觸發 CSS（columns 實際渲染用）
st.markdown("<div style='margin-top:8px'></div>", unsafe_allow_html=True)

# ==========================================
# 7. 走勢圖
# ==========================================
section_header("📈", "指數走勢")

_bench = load_benchmark()

if not df_hist.empty:
    st.plotly_chart(plot_chart(df_hist, _bench), use_container_width=True)

    # 對比數字（自基期起報酬：TSF vs 0050 vs 大盤）
    if _bench is not None and not _bench.empty:
        _tsf_ret = df_hist.iloc[-1]['Value'] - 100.0
        def _bret(col):
            s = pd.to_numeric(_bench[col], errors='coerce').dropna()
            return (s.iloc[-1] / s.iloc[0] - 1) * 100 if len(s) >= 2 else None
        _e, _t = _bret('etf0050'), _bret('taiex')
        def _pill(label, val, color):
            if val is None:
                return ''
            return (f'<span style="display:inline-block;margin:4px 10px 4px 0;padding:8px 14px;'
                    f'border-radius:10px;background:rgba(255,255,255,0.08);'
                    f'border:1px solid rgba(255,255,255,0.10);font-size:15px;white-space:nowrap">'
                    f'<span style="color:{color};font-size:12px">&#9679;</span> '
                    f'<span style="color:#EAEEF6;font-weight:600">{label}</span> '
                    f'<b style="color:{color};margin-left:2px">{"+"if val>=0 else ""}{val:.2f}%</b>'
                    f'</span>')
        st.markdown(
            '<div style="padding:4px 2px 8px;color:#B4BECF;font-size:14px;font-weight:600">自基期累積報酬對比</div>'
            + _pill('TSF-Top5', _tsf_ret, GOLD)
            + _pill('0050', _e, '#5BA3E8')
            + _pill('大盤報酬', _t, '#AAB4CC'),
            unsafe_allow_html=True)
        if _e is not None and _t is not None:
            _lead = _tsf_ret - max(_e, _t)
            st.caption(f"TSF-Top5 領先大盤／0050 約 {_lead:+.1f} 個百分點（同為含息報酬口徑）。")
else:
    st.info("尚無歷史資料，請先至管理後台執行初始化。")

# ==========================================
# 8. 成分基金表格
# ==========================================
_period = engine.get_period()  # 從 config 動態讀生效期別，換股後自動更新
_period_label = f" ({_period[:4]} {_period[4:]})" if _period else ""
section_header("🛡️", f"最新成分基金權重{_period_label}")

today_str = datetime.now().strftime("%Y%m%d")
_, components_data = engine.calculate_index(today_str)

# 今日資料未發布時，退回歷史最後一筆有效日期
if not isinstance(components_data, list) or len(components_data) == 0:
    _hist = engine.get_history()
    if not _hist.empty:
        last_date = str(int(_hist.sort_values('date').iloc[-1]['date']))
        _, components_data = engine.calculate_index(last_date)

# ── 表格欄位標頭 ──
st.markdown("""
<div class="fund-header">
    <span></span>
    <span>基金名稱</span>
    <span style="text-align:right;padding-right:16px">最新淨值</span>
    <span style="text-align:right;padding-right:16px">本期基金漲幅</span>
    <span style="text-align:center">權重</span>
</div>""", unsafe_allow_html=True)

if isinstance(components_data, list) and len(components_data) > 0:
    cons_df = pd.DataFrame(components_data)
    cons_df = cons_df.rename(columns={
        '基金名稱': 'name',
        '最新淨值': 'nav',
        '本期基金漲幅': 'pct',
        '權重': 'weight'
    })
    for i, row in cons_df.iterrows():
        color = FUND_COLORS[i % len(FUND_COLORS)]
        nav   = f"{float(row['nav']):.2f}" if pd.notnull(row.get('nav')) and str(row.get('nav')) != '--' else '--'
        pct   = row.get('pct', '--')
        try:
            pct_f   = float(str(pct).replace('%', '').replace('+', ''))
            pct_cls = "up" if pct_f >= 0 else "down"
            pct_str = f"{'+'if pct_f >= 0 else ''}{pct_f:.2f}%"
        except Exception:
            pct_cls, pct_str = "neu", str(pct)

        st.markdown(f"""
        <div class="fund-row" style="--fund-color:{color}">
            <div class="fund-rank" style="background:{color}">{i + 1}</div>
            <div class="fund-name">{row['name']}</div>
            <div class="fund-nav">{nav}</div>
            <div class="fund-pct {pct_cls}">{pct_str}</div>
            <div class="fund-weight">20%</div>
        </div>""", unsafe_allow_html=True)
else:
    # Fallback：無資料時顯示佔位
    fallback_names = ["統一奔騰", "安聯台灣科技", "路博邁台灣5G", "野村鴻運", "野村台灣運籌"]
    for i, name in enumerate(fallback_names):
        color = FUND_COLORS[i]
        st.markdown(f"""
        <div class="fund-row" style="--fund-color:{color}">
            <div class="fund-rank" style="background:{color}">{i + 1}</div>
            <div class="fund-name">{name}</div>
            <div class="fund-nav" style="color:#556080">--</div>
            <div class="fund-pct neu">--</div>
            <div class="fund-weight">20%</div>
        </div>""", unsafe_allow_html=True)

# ==========================================
# 8b. 上期成分回顧（換股後保留參考）
# ==========================================
_summary = engine.get_period_summary()
if _summary and _summary.get("constituents"):
    _sp = _summary.get("period", "")
    _sp_label = f"{_sp[:4]} {_sp[4:]}" if _sp else ""
    st.markdown('<div style="margin-top:28px"></div>', unsafe_allow_html=True)
    section_header("📋", f"上期成分回顧 ({_sp_label})")

    _idx_ret = _summary.get("index_return_pct")
    if _idx_ret is not None:
        _ic = "#FF4B4B" if _idx_ret >= 0 else "#00C853"
        _sd, _ed = _summary.get("start_date", ""), _summary.get("end_date", "")
        _rng = f"{_sd[:4]}/{_sd[4:6]}/{_sd[6:]} – {_ed[:4]}/{_ed[4:6]}/{_ed[6:]}" if _sd and _ed else ""
        st.markdown(
            f'<div style="padding:6px 4px 14px;color:#8899BB;font-size:14px">'
            f'{_rng}　指數報酬 '
            f'<span style="color:{_ic};font-weight:700">{"+"if _idx_ret>=0 else ""}{_idx_ret:.2f}%</span>'
            f'</div>', unsafe_allow_html=True)

    for i, c in enumerate(_summary["constituents"]):
        color = FUND_COLORS[i % len(FUND_COLORS)]
        ret = c.get("return_pct")
        if ret is None:
            ret_html = '<span style="color:#8899BB">--</span>'
        else:
            rc = "#FF4B4B" if ret >= 0 else "#00C853"
            ret_html = f'<span style="color:{rc};font-weight:600">{"+"if ret>=0 else ""}{ret:.2f}%</span>'
        if c.get("status") == "kept":
            tag = '<span style="color:#00C853">✅ 續抱</span>'
        else:
            rep = c.get("replaced_by")
            tag = f'<span style="color:#FF4B4B">❌ 換出{f" → {rep}" if rep else ""}</span>'
        st.markdown(
            f'<div style="display:flex;align-items:center;gap:12px;padding:11px 16px;'
            f'opacity:0.9;border-bottom:1px solid rgba(255,255,255,0.06)">'
            f'<div style="width:24px;height:24px;border-radius:50%;background:{color};color:#fff;'
            f'display:flex;align-items:center;justify-content:center;font-size:12px;font-weight:700">{i+1}</div>'
            f'<div style="flex:1;color:#CFD6E4">{c.get("name","")}</div>'
            f'<div style="width:90px;text-align:right">{ret_html}</div>'
            f'<div style="width:140px;text-align:right;font-size:13px">{tag}</div>'
            f'</div>', unsafe_allow_html=True)
    st.caption("半年績效＝該期起始至期末的基金淨值報酬；換股依 Tiger Score 532 長期評分，非短期漲幅。")

# ==========================================
# 9. 簡報下載
# ==========================================
st.markdown('<div class="rainbow-hr" style="margin-top:32px"></div>', unsafe_allow_html=True)
section_header("📄", "指數規格與簡報")

pdf_path = "tsf_presentation.pdf"
if os.path.exists(pdf_path):
    with open(pdf_path, "rb") as f:
        pdf_data = f.read()
    col_dl1, col_dl2 = st.columns([1, 4])
    with col_dl1:
        st.download_button(
            label="📥 下載完整簡報 (PDF)",
            data=pdf_data,
            file_name="tsf_presentation.pdf",
            mime="application/pdf"
        )
    with col_dl2:
        st.caption("👈 點擊下載完整指數規格書 (PDF)")
else:
    st.warning("⚠️  尚未偵測到簡報檔，請確認 `tsf_presentation.pdf` 已上傳至 GitHub。")

# ==========================================
# 10. 管理員後台
# ==========================================
st.markdown("---")
with st.expander("⚙️  管理員後台（需密碼）"):
    # 密碼只存在 Streamlit Secrets（ADMIN_PASSWORD），不可寫進程式碼
    try:
        admin_password = str(st.secrets.get("ADMIN_PASSWORD", ""))
    except FileNotFoundError:
        admin_password = ""   # 完全沒有設定 Secrets
    if not admin_password:
        st.warning("後台未啟用：尚未在 Streamlit Secrets 設定 ADMIN_PASSWORD。")
        password = ""
    else:
        password = st.text_input("請輸入管理員密碼", type="password")
    if admin_password and hmac.compare_digest(password.encode(), admin_password.encode()):
        st.success("✅ 驗證成功！")
        st.info(f"📅 資料庫目前更新至：**{last_updated_date}**")
        col_adm1, col_adm2 = st.columns(2)
        with col_adm1:
            st.write("#### 1. 重置（危險）")
            base_date = st.text_input("輸入基期日期", "20251231")
            if st.button("🚀 執行初始化（清空資料）"):
                success, msg = engine.initialize_index(base_date)
                if success:
                    st.success(msg)
        with col_adm2:
            st.write("#### 2. 智慧補齊")
            batch_end = st.text_input("補齊至日期 (End Date)", datetime.now().strftime("%Y%m%d"))
            if st.button("🔥 開始批次補齊"):
                pbar       = st.progress(0)
                status_txt = st.empty()
                res = engine.run_batch_update(
                    batch_end,
                    lambda p, m: (pbar.progress(p), status_txt.text(m))
                )
                pbar.progress(100)
                status_txt.text("Done!")
                st.success(res)
    elif password:
        st.error("❌ 密碼錯誤。")