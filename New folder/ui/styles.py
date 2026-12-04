"""NASA-inspired dark glassmorphism CSS for Climate Intelligence Platform."""

def inject_global_css():
    """Return the complete CSS string for the platform."""
    return """
<style>
/* ── Google Font ─────────────────────────────────────────── */
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800;900&family=JetBrains+Mono:wght@400;500;600&display=swap');

/* ── Root Variables ──────────────────────────────────────── */
:root {
    --bg-primary: #0a0e1a;
    --bg-secondary: #111827;
    --bg-card: rgba(255,255,255,0.03);
    --bg-card-hover: rgba(255,255,255,0.06);
    --accent-cyan: #00d4ff;
    --accent-green: #00ff88;
    --accent-amber: #ffaa00;
    --accent-red: #ff4444;
    --accent-purple: #a855f7;
    --text-primary: #e2e8f0;
    --text-secondary: #94a3b8;
    --text-muted: #64748b;
    --border-color: rgba(0,212,255,0.12);
    --glow-cyan: 0 0 20px rgba(0,212,255,0.2);
    --glow-green: 0 0 20px rgba(0,255,136,0.2);
    --glow-amber: 0 0 20px rgba(255,170,0,0.2);
    --glow-red: 0 0 20px rgba(255,68,68,0.2);
    --radius: 16px;
    --radius-sm: 10px;
    --radius-xs: 6px;
    --transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

/* ── Global Reset ────────────────────────────────────────── */
.stApp {
    background: linear-gradient(135deg, var(--bg-primary) 0%, #0d1321 50%, var(--bg-primary) 100%) !important;
    font-family: 'Inter', -apple-system, sans-serif !important;
}

.stApp::before {
    content: '';
    position: fixed;
    top: 0; left: 0; right: 0; bottom: 0;
    background:
        radial-gradient(ellipse at 20% 50%, rgba(0,212,255,0.04) 0%, transparent 50%),
        radial-gradient(ellipse at 80% 20%, rgba(168,85,247,0.03) 0%, transparent 50%),
        radial-gradient(ellipse at 50% 80%, rgba(0,255,136,0.02) 0%, transparent 50%);
    pointer-events: none;
    z-index: 0;
}

/* ── Sidebar ─────────────────────────────────────────────── */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, rgba(10,14,26,0.97) 0%, rgba(17,24,39,0.97) 100%) !important;
    border-right: 1px solid var(--border-color) !important;
    backdrop-filter: blur(20px) !important;
}

section[data-testid="stSidebar"] .stRadio > label {
    display: none !important;
}

section[data-testid="stSidebar"] .stRadio > div {
    display: flex;
    flex-direction: column;
    gap: 2px;
}

section[data-testid="stSidebar"] .stRadio > div > label {
    font-family: 'Inter', sans-serif !important;
    font-size: 0.85rem !important;
    font-weight: 500 !important;
    color: var(--text-secondary) !important;
    padding: 12px 16px !important;
    border-radius: var(--radius-sm) !important;
    cursor: pointer !important;
    transition: var(--transition) !important;
    border: 1px solid transparent !important;
    margin: 0 !important;
    background: transparent !important;
    letter-spacing: 0.02em;
}

section[data-testid="stSidebar"] .stRadio > div > label:hover {
    background: var(--bg-card-hover) !important;
    color: var(--text-primary) !important;
    border-color: var(--border-color) !important;
}

section[data-testid="stSidebar"] .stRadio > div > label[data-checked="true"],
section[data-testid="stSidebar"] .stRadio > div > label:has(input:checked) {
    background: rgba(0,212,255,0.08) !important;
    color: var(--accent-cyan) !important;
    border-color: rgba(0,212,255,0.25) !important;
    box-shadow: var(--glow-cyan) !important;
    font-weight: 600 !important;
}

section[data-testid="stSidebar"] .stRadio > div > label > div:first-child {
    display: none !important;
}

/* ── Hide Streamlit default page navigation in sidebar ───── */
div[data-testid="stSidebarNav"],
ul[data-testid="stSidebarNavItems"] {
    display: none !important;
}

/* ── Hide Streamlit defaults ─────────────────────────────── */
#MainMenu, footer, header {
    visibility: hidden !important;
}

.stDeployButton {
    display: none !important;
}

div[data-testid="stDecoration"] {
    display: none !important;
}

/* ── Typography ──────────────────────────────────────────── */
h1, h2, h3, h4, h5, h6 {
    font-family: 'Inter', sans-serif !important;
    color: var(--text-primary) !important;
    letter-spacing: -0.02em !important;
}

h1 {
    font-size: 1.6rem !important;
    font-weight: 800 !important;
    background: linear-gradient(135deg, var(--accent-cyan), var(--accent-purple)) !important;
    -webkit-background-clip: text !important;
    -webkit-text-fill-color: transparent !important;
    background-clip: text !important;
}

p, span, li, td, th, div {
    font-family: 'Inter', sans-serif !important;
}

/* ── Metric Cards ────────────────────────────────────────── */
div[data-testid="stMetric"] {
    background: var(--bg-card) !important;
    border: 1px solid var(--border-color) !important;
    border-radius: var(--radius) !important;
    padding: 20px 24px !important;
    backdrop-filter: blur(12px) !important;
    transition: var(--transition) !important;
}

div[data-testid="stMetric"]:hover {
    background: var(--bg-card-hover) !important;
    border-color: rgba(0,212,255,0.25) !important;
    box-shadow: var(--glow-cyan) !important;
    transform: translateY(-2px);
}

div[data-testid="stMetric"] label {
    color: var(--text-muted) !important;
    font-size: 0.75rem !important;
    font-weight: 600 !important;
    text-transform: uppercase !important;
    letter-spacing: 0.08em !important;
}

div[data-testid="stMetric"] [data-testid="stMetricValue"] {
    color: var(--text-primary) !important;
    font-family: 'JetBrains Mono', monospace !important;
    font-size: 1.8rem !important;
    font-weight: 700 !important;
}

div[data-testid="stMetric"] [data-testid="stMetricDelta"] {
    font-family: 'JetBrains Mono', monospace !important;
    font-size: 0.8rem !important;
}

/* ── Buttons ─────────────────────────────────────────────── */
.stButton > button {
    background: var(--bg-card) !important;
    color: var(--text-secondary) !important;
    border: 1px solid var(--border-color) !important;
    border-radius: var(--radius-sm) !important;
    font-family: 'Inter', sans-serif !important;
    font-weight: 500 !important;
    font-size: 0.85rem !important;
    padding: 8px 20px !important;
    transition: var(--transition) !important;
    backdrop-filter: blur(8px) !important;
    letter-spacing: 0.02em;
}

.stButton > button:hover {
    background: rgba(0,212,255,0.1) !important;
    color: var(--accent-cyan) !important;
    border-color: rgba(0,212,255,0.3) !important;
    box-shadow: var(--glow-cyan) !important;
    transform: translateY(-1px);
}

.stButton > button:active,
.stButton > button:focus {
    background: rgba(0,212,255,0.15) !important;
    color: var(--accent-cyan) !important;
    border-color: var(--accent-cyan) !important;
}

/* ── Selectbox & Inputs ──────────────────────────────────── */
.stSelectbox > div > div,
.stTextInput > div > div > input,
.stTextArea textarea {
    background: var(--bg-card) !important;
    border: 1px solid var(--border-color) !important;
    border-radius: var(--radius-sm) !important;
    color: var(--text-primary) !important;
    font-family: 'Inter', sans-serif !important;
    backdrop-filter: blur(8px) !important;
}

.stSelectbox > div > div:hover,
.stTextInput > div > div > input:focus,
.stTextArea textarea:focus {
    border-color: rgba(0,212,255,0.3) !important;
    box-shadow: var(--glow-cyan) !important;
}

/* ── DataFrame / Tables ──────────────────────────────────── */
.stDataFrame {
    border-radius: var(--radius) !important;
    overflow: hidden !important;
}

div[data-testid="stDataFrame"] > div {
    background: var(--bg-card) !important;
    border: 1px solid var(--border-color) !important;
    border-radius: var(--radius) !important;
}

/* ── Tabs ────────────────────────────────────────────────── */
.stTabs [data-baseweb="tab-list"] {
    gap: 4px !important;
    background: transparent !important;
    border-bottom: 1px solid var(--border-color) !important;
}

.stTabs [data-baseweb="tab"] {
    background: transparent !important;
    color: var(--text-muted) !important;
    border-radius: var(--radius-sm) var(--radius-sm) 0 0 !important;
    padding: 10px 20px !important;
    font-family: 'Inter', sans-serif !important;
    font-weight: 500 !important;
    font-size: 0.85rem !important;
    border: none !important;
    transition: var(--transition) !important;
}

.stTabs [data-baseweb="tab"]:hover {
    color: var(--text-primary) !important;
    background: var(--bg-card) !important;
}

.stTabs [aria-selected="true"] {
    color: var(--accent-cyan) !important;
    background: rgba(0,212,255,0.08) !important;
    border-bottom: 2px solid var(--accent-cyan) !important;
}

/* ── Expander ────────────────────────────────────────────── */
.streamlit-expanderHeader {
    background: var(--bg-card) !important;
    border: 1px solid var(--border-color) !important;
    border-radius: var(--radius-sm) !important;
    color: var(--text-primary) !important;
    font-family: 'Inter', sans-serif !important;
    font-weight: 500 !important;
}

details {
    background: var(--bg-card) !important;
    border: 1px solid var(--border-color) !important;
    border-radius: var(--radius-sm) !important;
}

/* ── Progress bar ────────────────────────────────────────── */
.stProgress > div > div > div > div {
    background: linear-gradient(90deg, var(--accent-cyan), var(--accent-purple)) !important;
    border-radius: 10px !important;
}

/* ── Scrollbar ───────────────────────────────────────────── */
::-webkit-scrollbar {
    width: 6px;
    height: 6px;
}
::-webkit-scrollbar-track {
    background: var(--bg-primary);
}
::-webkit-scrollbar-thumb {
    background: rgba(0,212,255,0.2);
    border-radius: 3px;
}
::-webkit-scrollbar-thumb:hover {
    background: rgba(0,212,255,0.4);
}

/* ── Custom Glass Card ───────────────────────────────────── */
.glass-card {
    background: rgba(255,255,255,0.03);
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    border: 1px solid rgba(0,212,255,0.12);
    border-radius: 16px;
    padding: 24px;
    transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

.glass-card:hover {
    background: rgba(255,255,255,0.05);
    border-color: rgba(0,212,255,0.25);
    box-shadow: 0 0 30px rgba(0,212,255,0.15);
}

/* ── Status Pulse ────────────────────────────────────────── */
@keyframes pulse-green {
    0%, 100% { box-shadow: 0 0 0 0 rgba(0,255,136,0.6); }
    50% { box-shadow: 0 0 0 6px rgba(0,255,136,0); }
}

@keyframes pulse-red {
    0%, 100% { box-shadow: 0 0 0 0 rgba(255,68,68,0.6); }
    50% { box-shadow: 0 0 0 6px rgba(255,68,68,0); }
}

@keyframes glow-breathe {
    0%, 100% { opacity: 0.6; }
    50% { opacity: 1; }
}

.status-dot-online {
    display: inline-block;
    width: 8px; height: 8px;
    background: #00ff88;
    border-radius: 50%;
    animation: pulse-green 2s infinite;
    margin-right: 6px;
}

.status-dot-offline {
    display: inline-block;
    width: 8px; height: 8px;
    background: #ff4444;
    border-radius: 50%;
    animation: pulse-red 2s infinite;
    margin-right: 6px;
}

/* ── Risk Level Colors ───────────────────────────────────── */
.risk-low { color: #00ff88 !important; }
.risk-moderate { color: #ffaa00 !important; }
.risk-high { color: #ff6b35 !important; }
.risk-critical { color: #ff4444 !important; }

/* ── Metric Card Variants ────────────────────────────────── */
.metric-cyan { border-left: 3px solid #00d4ff !important; }
.metric-green { border-left: 3px solid #00ff88 !important; }
.metric-amber { border-left: 3px solid #ffaa00 !important; }
.metric-red { border-left: 3px solid #ff4444 !important; }
.metric-purple { border-left: 3px solid #a855f7 !important; }

/* ── Section Header ──────────────────────────────────────── */
.section-header {
    font-family: 'Inter', sans-serif;
    font-size: 0.7rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.15em;
    color: #64748b;
    padding: 8px 0;
    margin-bottom: 12px;
    border-bottom: 1px solid rgba(0,212,255,0.08);
}

/* ── Header Bar ──────────────────────────────────────────── */
.header-bar {
    background: rgba(255,255,255,0.02);
    backdrop-filter: blur(16px);
    border: 1px solid rgba(0,212,255,0.1);
    border-radius: 16px;
    padding: 16px 28px;
    margin-bottom: 24px;
    display: flex;
    align-items: center;
    justify-content: space-between;
}

.header-title {
    font-family: 'Inter', sans-serif;
    font-size: 1.1rem;
    font-weight: 800;
    letter-spacing: 0.06em;
    background: linear-gradient(135deg, #00d4ff, #a855f7);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}

.header-subtitle {
    font-family: 'Inter', sans-serif;
    font-size: 0.7rem;
    color: #64748b;
    font-weight: 400;
    letter-spacing: 0.03em;
    margin-top: 2px;
}

.header-status {
    display: flex;
    align-items: center;
    gap: 8px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.7rem;
    color: #00ff88;
    font-weight: 500;
    letter-spacing: 0.05em;
}

/* ── Footer Bar ──────────────────────────────────────────── */
.footer-bar {
    background: rgba(255,255,255,0.02);
    backdrop-filter: blur(12px);
    border: 1px solid rgba(0,212,255,0.08);
    border-radius: 12px;
    padding: 12px 24px;
    margin-top: 32px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 16px;
}

.footer-item {
    display: flex;
    align-items: center;
    gap: 8px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.65rem;
    color: #64748b;
    letter-spacing: 0.03em;
}

.footer-item .label { color: #475569; text-transform: uppercase; font-weight: 600; letter-spacing: 0.08em; }
.footer-item .value { color: #94a3b8; }
.footer-item .value.online { color: #00ff88; }

/* ── Anomaly Badge ───────────────────────────────────────── */
.badge {
    display: inline-block;
    padding: 3px 10px;
    border-radius: 20px;
    font-family: 'Inter', sans-serif;
    font-size: 0.65rem;
    font-weight: 700;
    letter-spacing: 0.06em;
    text-transform: uppercase;
}
.badge-high { background: rgba(255,68,68,0.15); color: #ff4444; border: 1px solid rgba(255,68,68,0.3); }
.badge-moderate { background: rgba(255,170,0,0.15); color: #ffaa00; border: 1px solid rgba(255,170,0,0.3); }
.badge-low { background: rgba(0,255,136,0.15); color: #00ff88; border: 1px solid rgba(0,255,136,0.3); }
.badge-normal { background: rgba(0,212,255,0.1); color: #00d4ff; border: 1px solid rgba(0,212,255,0.2); }

/* ── Risk Gauge Card ─────────────────────────────────────── */
.risk-gauge-card {
    background: rgba(255,255,255,0.03);
    backdrop-filter: blur(12px);
    border: 1px solid rgba(0,212,255,0.12);
    border-radius: 16px;
    padding: 24px;
    text-align: center;
    transition: all 0.3s ease;
    min-height: 220px;
}

.risk-gauge-card:hover {
    border-color: rgba(0,212,255,0.3);
    box-shadow: 0 0 30px rgba(0,212,255,0.1);
    transform: translateY(-3px);
}

.risk-gauge-card .risk-title {
    font-family: 'Inter', sans-serif;
    font-size: 0.7rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.12em;
    color: #94a3b8;
    margin-bottom: 16px;
}

.risk-gauge-card .risk-score {
    font-family: 'JetBrains Mono', monospace;
    font-size: 2.8rem;
    font-weight: 800;
    line-height: 1;
    margin-bottom: 4px;
}

.risk-gauge-card .risk-max {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.8rem;
    color: #475569;
    margin-bottom: 12px;
}

.risk-gauge-card .risk-level {
    font-family: 'Inter', sans-serif;
    font-size: 0.75rem;
    font-weight: 700;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    padding: 4px 14px;
    border-radius: 20px;
    display: inline-block;
}

/* ── Impact Sector Card ──────────────────────────────────── */
.sector-card {
    background: rgba(255,255,255,0.03);
    backdrop-filter: blur(12px);
    border: 1px solid rgba(0,212,255,0.12);
    border-radius: 16px;
    padding: 20px;
    transition: all 0.3s ease;
}

.sector-card:hover {
    border-color: rgba(0,212,255,0.25);
    box-shadow: 0 0 20px rgba(0,212,255,0.1);
}

.sector-card .sector-title {
    font-family: 'Inter', sans-serif;
    font-size: 0.85rem;
    font-weight: 700;
    color: #e2e8f0;
    margin-bottom: 8px;
}

.sector-card .sector-risk {
    font-family: 'Inter', sans-serif;
    font-size: 0.7rem;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    margin-bottom: 12px;
}

.sector-card .sector-impact {
    font-family: 'Inter', sans-serif;
    font-size: 0.78rem;
    color: #94a3b8;
    line-height: 1.6;
}

.sector-card .impact-item {
    padding: 4px 0;
    border-bottom: 1px solid rgba(255,255,255,0.03);
}

.sector-card .impact-item::before {
    content: '▸ ';
    color: #00d4ff;
}

/* ── AI Chat ─────────────────────────────────────────────── */
.ai-response {
    background: rgba(255,255,255,0.03);
    backdrop-filter: blur(12px);
    border: 1px solid rgba(0,212,255,0.12);
    border-radius: 16px;
    padding: 24px;
    font-family: 'Inter', sans-serif;
    color: #e2e8f0;
    line-height: 1.7;
}

.ai-response .section-title {
    font-size: 0.75rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.12em;
    color: #00d4ff;
    margin-top: 20px;
    margin-bottom: 8px;
    padding-bottom: 6px;
    border-bottom: 1px solid rgba(0,212,255,0.15);
}

.ai-response .section-title:first-child {
    margin-top: 0;
}

/* ── System Health Grid ──────────────────────────────────── */
.health-item {
    background: rgba(255,255,255,0.03);
    backdrop-filter: blur(12px);
    border: 1px solid rgba(0,212,255,0.12);
    border-radius: 12px;
    padding: 16px 20px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    transition: all 0.3s ease;
}

.health-item:hover {
    border-color: rgba(0,212,255,0.25);
}

.health-item .service-name {
    font-family: 'Inter', sans-serif;
    font-size: 0.82rem;
    font-weight: 500;
    color: #e2e8f0;
}

.health-item .service-status {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.72rem;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
}

.health-item .service-status.online { color: #00ff88; }
.health-item .service-status.offline { color: #ff4444; }
.health-item .service-status.degraded { color: #ffaa00; }

/* ── Columns gap fix ─────────────────────────────────────── */
div[data-testid="stHorizontalBlock"] {
    gap: 12px !important;
}

/* ── Plotly Charts ───────────────────────────────────────── */
.js-plotly-plot .plotly .modebar {
    background: transparent !important;
}

.js-plotly-plot .plotly .modebar-btn path {
    fill: #64748b !important;
}

.js-plotly-plot .plotly .modebar-btn:hover path {
    fill: #00d4ff !important;
}
</style>
"""
