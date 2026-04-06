import streamlit as st
import os, json

from cases_data import LOCAL_CASES, LAWYERS, CATEGORIES
from gemini_api import analyze_case, score_matches, detect_category
from pdf_report import generate_pdf

# ── Page config ──────────────────────────────────────────────
st.set_page_config(
    page_title="LexMatch AI",
    page_icon="⚖️",
    layout="wide"
)

# ── Custom CSS ───────────────────────────────────────────────
st.markdown("""
<style>
  @import url('https://fonts.googleapis.com/css2?family=Playfair+Display:wght@400;700&family=Source+Sans+3&display=swap');
  
  html, body, [class*="css"] { 
    font-family: 'Source Sans 3', sans-serif;
    background-color: #070a0e;
    color: #e2d9c8;
  }
  .main { background: #070a0e; }
  h1,h2,h3 { font-family: 'Playfair Display', serif; color: #c8b47a; }
  
  .case-card {
    background: #0c0f14; border: 1px solid #1e2530;
    border-radius: 12px; padding: 16px; margin-bottom: 12px;
    cursor: pointer; transition: all 0.2s;
  }
  .case-card:hover { border-color: #b8963e; }
  
  .match-high   { color: #27ae60; font-weight: bold; font-size: 18px; }
  .match-medium { color: #f39c12; font-weight: bold; font-size: 18px; }
  .match-low    { color: #e74c3c; font-weight: bold; font-size: 18px; }
  
  .stButton > button {
    background: linear-gradient(135deg, #b8963e, #7a5f1a);
    color: white; border: none; border-radius: 8px;
    padding: 10px 28px; font-weight: 600; font-size: 15px;
  }
  .stButton > button:hover { opacity: 0.9; }
  
  .metric-box {
    background: #0c0f14; border: 1px solid #1e2530;
    border-radius: 10px; padding: 14px; text-align: center;
  }
  
  div[data-testid="stSelectbox"] label { color: #b8963e; }
  div[data-testid="stTextArea"] label { color: #b8963e; }
</style>
""", unsafe_allow_html=True)

# ── Session state ─────────────────────────────────────────────
if "step" not in st.session_state:
    st.session_state.step = 0
    st.session_state.category = None
    st.session_state.case_desc = ""
    st.session_state.results = []
    st.session_state.analysis = None

# ── Header ────────────────────────────────────────────────────
st.markdown("""
<div style='text-align:center; padding: 30px 0 10px'>
  <div style='font-size:11px; letter-spacing:6px; color:#b8963e; margin-bottom:8px'>LAW & JUSTICE · HACKATHON</div>
  <h1 style='font-size:48px; margin:0; background:linear-gradient(135deg,#f0e6c8,#b8963e);
     -webkit-background-clip:text; -webkit-text-fill-color:transparent'>LexMatch AI</h1>
  <p style='color:#4a4535; margin-top:6px'>Case Analysis · Precedent Matching · Lawyer Intelligence</p>
</div>
""", unsafe_allow_html=True)

# Step indicator
steps = ["📂 Category", "📝 Describe", "🔍 Results"]
cols = st.columns(len(steps))
for i, (col, label) in enumerate(zip(cols, steps)):
    with col:
        color = "#b8963e" if i <= st.session_state.step else "#2a2e38"
        st.markdown(f"<div style='text-align:center; color:{color}; font-weight:600'>{label}</div>", unsafe_allow_html=True)

st.markdown("---")

# ═══════════════════════════════════════════════
# STEP 0 — Category Selection
# ═══════════════════════════════════════════════
if st.session_state.step == 0:
    st.markdown("### Select Case Category")
    st.markdown("<p style='color:#4a4535'>Choose the area of law that applies to your case</p>", unsafe_allow_html=True)

    cols = st.columns(3)
    for i, cat in enumerate(CATEGORIES):
        with cols[i % 3]:
            selected = st.session_state.category == cat["id"]
            border = "#b8963e" if selected else "#1e2530"
            if st.button(f"{cat['icon']} {cat['label']}", key=f"cat_{cat['id']}", use_container_width=True):
                st.session_state.category = cat["id"]
                st.rerun()
            if selected:
                st.markdown(f"<div style='text-align:center; color:#b8963e; font-size:12px; margin-top:-10px'>✓ Selected</div>", unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)
    if st.session_state.category:
        st.success(f"Selected: **{st.session_state.category.title()}**")
        if st.button("Continue →", use_container_width=False):
            st.session_state.step = 1
            st.rerun()

# ═══════════════════════════════════════════════
# STEP 1 — Describe Case
# ═══════════════════════════════════════════════
elif st.session_state.step == 1:
    st.markdown(f"### Describe Your Case")
    st.markdown(f"<span style='background:#b8963e20; border:1px solid #b8963e; border-radius:8px; padding:4px 12px; color:#b8963e; font-size:13px'>Category: {st.session_state.category.title()}</span>", unsafe_allow_html=True)
    st.markdown("<br>", unsafe_allow_html=True)

    case_text = st.text_area(
        "Describe your case in detail",
        placeholder="Example: My landlord illegally evicted me without notice and kept my ₹50,000 security deposit. I have a signed agreement and payment receipts...",
        height=220,
        key="case_input"
    )

    col1, col2 = st.columns([1, 4])
    with col1:
        if st.button("← Back"):
            st.session_state.step = 0
            st.rerun()
    with col2:
        if st.button("🔍 Analyze Case →", disabled=len(case_text) < 50):
            st.session_state.case_desc = case_text

            with st.spinner("🤖 AI is analyzing your case against local court database..."):
                try:
                    # Score all cases
                    scores = score_matches(case_text, LOCAL_CASES)
                    scored = []
                    for case in LOCAL_CASES:
                        idx = LOCAL_CASES.index(case)
                        score_obj = next((s for s in scores if s["index"] == idx), {"score": 0, "reason": ""})
                        scored.append({**case, "matchScore": score_obj["score"], "matchReason": score_obj["reason"]})
                    scored.sort(key=lambda x: x["matchScore"], reverse=True)
                    st.session_state.results = scored

                    # Full AI analysis
                    analysis = analyze_case(case_text, st.session_state.category, scored)
                    st.session_state.analysis = analysis

                    st.session_state.step = 2
                    st.rerun()
                except Exception as e:
                    st.error(f"❌ Error: {str(e)}. Check your GEMINI_KEY in .env file.")

# ═══════════════════════════════════════════════
# STEP 2 — Results
# ═══════════════════════════════════════════════
elif st.session_state.step == 2:
    results  = st.session_state.results
    analysis = st.session_state.analysis

    # ── AI Assessment ─────────────────────────
    st.markdown("### 🤖 AI Legal Assessment")
    strength_color = {"Strong": "#27ae60", "Moderate": "#f39c12", "Weak": "#e74c3c"}.get(analysis.get("caseStrength"), "#b8963e")

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.markdown(f"<div class='metric-box'><div style='font-size:11px;color:#4a4535'>CASE STRENGTH</div><div style='font-size:22px;font-weight:700;color:{strength_color}'>{analysis.get('caseStrength','—')}</div></div>", unsafe_allow_html=True)
    with col2:
        st.markdown(f"<div class='metric-box'><div style='font-size:11px;color:#4a4535'>RELEVANT LAW</div><div style='font-size:13px;color:#b8963e;font-weight:600'>{analysis.get('relevantLaw','—')}</div></div>", unsafe_allow_html=True)
    with col3:
        st.markdown(f"<div class='metric-box'><div style='font-size:11px;color:#4a4535'>TIMELINE</div><div style='font-size:13px;color:#8090a0;font-weight:600'>{analysis.get('timeline','—')}</div></div>", unsafe_allow_html=True)
    with col4:
        st.markdown(f"<div class='metric-box'><div style='font-size:11px;color:#4a4535'>STRENGTH SCORE</div><div style='font-size:22px;font-weight:700;color:{strength_color}'>{analysis.get('strengthScore','—')}%</div></div>", unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)
    st.info(f"📋 **Assessment:** {analysis.get('summary', '')}")
    st.warning(f"⚡ **Urgent Action:** {analysis.get('urgentAction', '')}")

    if analysis.get("riskFactors"):
        st.markdown("**⚠️ Risk Factors:**")
        for r in analysis["riskFactors"]:
            st.markdown(f"- {r}")

    st.markdown("---")

    # ── Tabs ─────────────────────────────────
    tab1, tab2 = st.tabs(["📋 Matched Cases", "👤 Lawyers"])

    with tab1:
        st.markdown("### Cases Matched From Local Database")
        for i, case in enumerate(results):
            score = case["matchScore"]
            color_class = "match-high" if score >= 70 else "match-medium" if score >= 40 else "match-low"

            with st.expander(f"{'🥇' if i==0 else '📁'} {case['title']} — Match: {score}%", expanded=(i==0)):
                col1, col2 = st.columns([2, 1])
                with col1:
                    st.markdown(f"**Court:** {case['court']} · **Year:** {case['year']}")
                    st.markdown(f"**Summary:** {case['summary']}")
                    if case.get("matchReason"):
                        st.markdown(f"🎯 **Why matched:** {case['matchReason']}")
                with col2:
                    st.markdown(f"**Outcome:** ✅ {case['outcome']}")
                    st.markdown(f"**Sentence:** {case['sentence']}")
                    st.progress(score / 100)
                    st.markdown(f"<span class='{color_class}'>{score}% Match</span>", unsafe_allow_html=True)

                # Lawyer info for this case
                lawyer_name = case["lawyer"]
                if lawyer_name in LAWYERS:
                    l = LAWYERS[lawyer_name]
                    st.markdown("---")
                    st.markdown(f"**👤 Handling Lawyer:** {lawyer_name}")
                    st.markdown(f"📞 `{l['phone']}` · ✉️ `{l['email']}` · 🏆 {l['wins']}W/{l['losses']}L · ⭐ {l['rating']}")

    with tab2:
        st.markdown("### Lawyer Intelligence Database")
        for name, l in LAWYERS.items():
            win_rate = round((l["wins"] / (l["wins"] + l["losses"])) * 100)
            related = [r for r in results if r["lawyer"] == name]
            avg_match = round(sum(r["matchScore"] for r in related) / len(related)) if related else 0

            with st.expander(f"👤 {name} — {l['specialization']} · ⭐ {l['rating']}"):
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("Wins", l["wins"], delta=None)
                    st.metric("Losses", l["losses"], delta=None)
                with col2:
                    st.metric("Win Rate", f"{win_rate}%")
                    st.metric("Experience", l["experience"])
                with col3:
                    st.metric("Rating", f"⭐ {l['rating']}")
                    if avg_match > 0:
                        st.metric("Avg Match to Your Case", f"{avg_match}%")

                st.progress(win_rate / 100)
                st.markdown(f"📞 **Phone:** `{l['phone']}`")
                st.markdown(f"✉️ **Email:** `{l['email']}`")
                st.markdown(f"📍 **Office:** {l['office']}")
                st.markdown(f"💼 **Charges:** {l['charges']}")

    # ── PDF Download ──────────────────────────
    st.markdown("---")
    st.markdown("### 📄 Download Full Report")
    pdf_buffer = generate_pdf(
        st.session_state.case_desc,
        st.session_state.category,
        analysis, results, LAWYERS
    )
    st.download_button(
        label="⬇️ Download PDF Report",
        data=pdf_buffer,
        file_name="LexMatch_Legal_Report.pdf",
        mime="application/pdf",
        use_container_width=True
    )

    if st.button("↩ Analyze Another Case", use_container_width=False):
        st.session_state.step = 0
        st.session_state.category = None
        st.session_state.case_desc = ""
        st.session_state.results = []
        st.session_state.analysis = None
        st.rerun()