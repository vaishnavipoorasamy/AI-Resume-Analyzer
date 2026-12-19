"""
app.py
------
Main Streamlit application: sidebar navigation + 5 pages.
Run with:  streamlit run app.py
"""

import os
from html import escape

import streamlit as st

from modules.gemini_client import GeminiError
from modules.job_matcher import match_resume_to_job
from modules.recommender import generate_recommendations
from modules.resume_parser import ResumeParseError, extract_text_from_pdf
from modules.skill_extractor import extract_resume_info

st.set_page_config(page_title="AI Resume Analyzer", page_icon="📄", layout="wide")

# ----------------------------------------------------------------------------
# Styling (white + light lavender, rounded cards)
# ----------------------------------------------------------------------------
st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
html, body, [class*="css"], .stApp { font-family: 'Inter', sans-serif; }
.block-container { padding-top: 2rem; max-width: 1100px; }
.hero { background: linear-gradient(135deg, #F3EEFF 0%, #E6DCFF 100%); border-radius: 24px;
        padding: 2rem 2.2rem; margin-bottom: 1.5rem; border: 1px solid #E0D5FA; }
.hero h1 { margin: 0 0 .4rem 0; color: #2D2A3E; font-size: 2rem; }
.hero p { margin: 0; color: #5A5670; font-size: 1.05rem; }
.card { background: #FFFFFF; border: 1px solid #E4DBFA; border-radius: 18px; padding: 1.1rem 1.4rem;
        box-shadow: 0 4px 14px rgba(124, 92, 252, .08); margin-bottom: 1rem; }
.card h4 { margin: 0 0 .5rem 0; color: #4B33B8; }
.card p, .card li { color: #3B3852; }
.chip { display: inline-block; padding: 4px 13px; margin: 3px 4px 3px 0; border-radius: 999px;
        background: #EFE9FF; color: #5B3FD6; font-size: .85rem; font-weight: 500; }
.chip.good { background: #E3F6EC; color: #1E7A4C; }
.chip.bad { background: #FDE8EA; color: #B3263A; }
.ring { width: 170px; height: 170px; border-radius: 50%; display: flex; align-items: center;
        justify-content: center; margin: 0 auto; }
.ring-inner { width: 128px; height: 128px; border-radius: 50%; background: #fff; display: flex;
              flex-direction: column; align-items: center; justify-content: center; }
.ring-inner .num { font-size: 2.2rem; font-weight: 700; color: #2D2A3E; line-height: 1; }
.ring-inner .lbl { font-size: .8rem; color: #7A7694; margin-top: 4px; }
.small { color: #7A7694; font-size: .85rem; }
section[data-testid="stSidebar"] { border-right: 1px solid #E4DBFA; }
div.stButton > button { border-radius: 12px; font-weight: 600; padding: .55rem 1.3rem; }
</style>
""",
    unsafe_allow_html=True,
)


# ----------------------------------------------------------------------------
# Small helper functions for the UI
# ----------------------------------------------------------------------------
def chips(items, kind=""):
    """Return HTML for a row of rounded skill chips."""
    if not items:
        return "<span class='small'>Nothing found.</span>"
    return "".join(f"<span class='chip {kind}'>{escape(str(i))}</span>" for i in items)


def card(title, body_html):
    st.markdown(f"<div class='card'><h4>{escape(title)}</h4>{body_html}</div>", unsafe_allow_html=True)


def score_ring(score):
    color = "#2EAF72" if score >= 70 else "#F2A31B" if score >= 40 else "#E5484D"
    st.markdown(
        f"<div class='ring' style='background: conic-gradient({color} {score * 3.6}deg, #E9E3FA 0deg);'>"
        f"<div class='ring-inner'><span class='num'>{score}%</span><span class='lbl'>Match score</span></div></div>",
        unsafe_allow_html=True,
    )


def need_resume():
    if "resume_info" not in st.session_state:
        st.info("Please upload and analyze a resume first (go to **Resume Upload** in the sidebar).")
        return True
    return False


# ----------------------------------------------------------------------------
# Sidebar navigation
# ----------------------------------------------------------------------------
PAGES = ["🏠 Home", "📤 Resume Upload", "🔍 Resume Analysis", "🎯 Job Matching", "💡 AI Recommendations"]

with st.sidebar:
    st.markdown("## 📄 Resume Analyzer")
    st.caption("Powered by Google Gemini")
    page = st.radio("Navigate", PAGES, label_visibility="collapsed")
    st.divider()
    st.markdown("**Progress**")
    st.write(("✅" if "resume" in st.session_state else "⬜") + " Resume uploaded")
    st.write(("✅" if "resume_info" in st.session_state else "⬜") + " Resume analyzed")
    st.write(("✅" if "match" in st.session_state else "⬜") + " Job matched")
    st.write(("✅" if "recs" in st.session_state else "⬜") + " Recommendations")
    st.divider()
    key_ok = bool((os.getenv("GEMINI_API_KEY") or "").strip())
    st.write("✅ API key found" if key_ok else "❌ API key missing (check .env)")


# ----------------------------------------------------------------------------
# Page 1: Home
# ----------------------------------------------------------------------------
if page == PAGES[0]:
    st.markdown(
        "<div class='hero'><h1>AI-Powered Resume Analyzer</h1>"
        "<p>Upload your resume, compare it with a job description, and get personalised "
        "suggestions to improve it, all powered by Generative AI.</p></div>",
        unsafe_allow_html=True,
    )
    c1, c2 = st.columns(2)
    with c1:
        card("1. Resume Upload", "<p>Upload a PDF resume. The text is extracted and shown to you.</p>")
        card("3. Job Matching", "<p>Paste a job description and see matching skills, missing skills and an explainable score.</p>")
    with c2:
        card("2. Resume Analysis", "<p>Gemini extracts technical skills, soft skills, education, projects and experience.</p>")
        card("4. AI Recommendations", "<p>Get skills to learn, project ideas and resume improvement tips.</p>")
    card(
        "How to use",
        "<ol><li>Open <b>Resume Upload</b> and upload your PDF</li>"
        "<li>Click <b>Analyze with Gemini</b></li>"
        "<li>View results in <b>Resume Analysis</b></li>"
        "<li>Paste a job description in <b>Job Matching</b></li>"
        "<li>Open <b>AI Recommendations</b> for your improvement plan</li></ol>",
    )

# ----------------------------------------------------------------------------
# Page 2: Resume Upload
# ----------------------------------------------------------------------------
elif page == PAGES[1]:
    st.title("Resume Upload")
    uploaded = st.file_uploader("Upload your resume (PDF only)", type=["pdf"])

    if uploaded is not None:
        # Parse only when a new file is uploaded
        if st.session_state.get("file_name") != uploaded.name:
            try:
                with st.spinner("Reading PDF..."):
                    parsed = extract_text_from_pdf(uploaded)
                st.session_state["resume"] = parsed
                st.session_state["file_name"] = uploaded.name
                # A new resume means old results are no longer valid
                for key in ("resume_info", "match", "recs"):
                    st.session_state.pop(key, None)
            except ResumeParseError as error:
                st.session_state.pop("resume", None)
                st.session_state.pop("file_name", None)
                st.error(f"❌ {error}")

    if "resume" in st.session_state:
        data = st.session_state["resume"]
        st.success(f"✅ Extracted text from **{st.session_state['file_name']}**")
        m1, m2, m3 = st.columns(3)
        m1.metric("Pages", data["pages"])
        m2.metric("Words", data["words"])
        m3.metric("Characters", data["characters"])

        with st.expander("View extracted text", expanded=True):
            st.text_area("Extracted text", data["text"], height=320, disabled=True, label_visibility="collapsed")

        if st.button("✨ Analyze with Gemini", type="primary"):
            try:
                with st.spinner("Gemini is reading your resume..."):
                    st.session_state["resume_info"] = extract_resume_info(data["text"])
                    st.session_state.pop("match", None)
                    st.session_state.pop("recs", None)
                st.success("Analysis complete! Open **Resume Analysis** in the sidebar.")
            except GeminiError as error:
                st.error(f"❌ {error}")
    else:
        st.info("No resume uploaded yet. Choose a PDF above.")

# ----------------------------------------------------------------------------
# Page 3: Resume Analysis
# ----------------------------------------------------------------------------
elif page == PAGES[2]:
    st.title("Resume Analysis")
    if not need_resume():
        info = st.session_state["resume_info"]

        if info["candidate_name"] or info["summary"]:
            card(info["candidate_name"] or "Profile summary", f"<p>{escape(info['summary'])}</p>")

        tab1, tab2, tab3, tab4, tab5 = st.tabs(
            ["Technical Skills", "Soft Skills", "Education", "Projects", "Experience"]
        )
        with tab1:
            card(f"Technical Skills ({len(info['technical_skills'])})", chips(info["technical_skills"]))
        with tab2:
            card(f"Soft Skills ({len(info['soft_skills'])})", chips(info["soft_skills"]))
        with tab3:
            if not info["education"]:
                st.info("No education details found.")
            for e in info["education"]:
                body = (
                    f"<p><b>{escape(str(e.get('institution', '')))}</b><br>"
                    f"<span class='small'>{escape(str(e.get('year', '')))}</span></p>"
                    f"<p>{escape(str(e.get('details', '')))}</p>"
                )
                card(str(e.get("degree") or "Education"), body)
        with tab4:
            if not info["projects"]:
                st.info("No projects found.")
            for p in info["projects"]:
                techs = p.get("technologies") or []
                body = f"<p>{escape(str(p.get('description', '')))}</p>{chips(techs if isinstance(techs, list) else [techs])}"
                card(str(p.get("name") or "Project"), body)
        with tab5:
            if not info["experience"]:
                st.info("No work experience found.")
            for x in info["experience"]:
                points = x.get("highlights") or []
                points = points if isinstance(points, list) else [points]
                bullets = "".join(f"<li>{escape(str(h))}</li>" for h in points)
                body = (
                    f"<p><b>{escape(str(x.get('company', '')))}</b> "
                    f"<span class='small'>{escape(str(x.get('duration', '')))}</span></p><ul>{bullets}</ul>"
                )
                card(str(x.get("role") or "Experience"), body)

# ----------------------------------------------------------------------------
# Page 4: Job Matching
# ----------------------------------------------------------------------------
elif page == PAGES[3]:
    st.title("Job Matching")
    if not need_resume():
        jd = st.text_area("Paste the job description here", height=220, key="jd_text",
                          placeholder="Paste the full job description...")
        if st.button("🎯 Match my resume", type="primary"):
            if len(jd.strip()) < 40:
                st.warning("Please paste a longer job description (at least a few lines).")
            else:
                try:
                    with st.spinner("Comparing your resume with the job..."):
                        st.session_state["match"] = match_resume_to_job(st.session_state["resume_info"], jd)
                        st.session_state.pop("recs", None)
                except GeminiError as error:
                    st.error(f"❌ {error}")

        if "match" in st.session_state:
            m = st.session_state["match"]
            if not m["skill_checks"]:
                st.warning("No skills could be identified in that job description. Try pasting more details.")
            else:
                st.divider()
                if m["job_title"]:
                    st.subheader(f"Role: {m['job_title']}")
                left, right = st.columns([1, 2])
                with left:
                    score_ring(m["score"])
                with right:
                    card("Overall fit", f"<p>{escape(m['overall_comment'])}</p>")

                c1, c2 = st.columns(2)
                with c1:
                    card(f"✅ Matching skills ({len(m['matching_skills'])})", chips(m["matching_skills"], "good"))
                with c2:
                    card(f"❌ Missing skills ({len(m['missing_skills'])})", chips(m["missing_skills"], "bad"))

                st.markdown("#### How was the score calculated?")
                lines = []
                if m["required_total"]:
                    lines.append(
                        f"<li>Required skills: <b>{m['required_matched']} of {m['required_total']}</b> matched "
                        f"→ {m['req_points']} points</li>"
                    )
                if m["preferred_total"]:
                    lines.append(
                        f"<li>Preferred skills: <b>{m['preferred_matched']} of {m['preferred_total']}</b> matched "
                        f"→ {m['pref_points']} points</li>"
                    )
                card(
                    f"Score = {m['score']}%",
                    f"<ul>{''.join(lines)}</ul>"
                    "<p class='small'>Required skills carry 80 points and preferred skills 20 points "
                    "(100 for required if the job lists no preferred skills). "
                    "The percentage is calculated by the app, not guessed by the AI.</p>",
                )

                with st.expander("See skill-by-skill evidence"):
                    for c in m["skill_checks"]:
                        icon = "✅" if c["matched"] else "❌"
                        st.markdown(f"{icon} **{c['skill']}** ({c['importance']}): {c['evidence']}")

# ----------------------------------------------------------------------------
# Page 5: AI Recommendations
# ----------------------------------------------------------------------------
elif page == PAGES[4]:
    st.title("AI Recommendations")
    if not need_resume():
        if "match" in st.session_state:
            st.caption("Recommendations will be tailored to your job match results.")
        else:
            st.caption("Tip: run **Job Matching** first for advice tailored to a specific job.")

        if st.button("💡 Generate recommendations", type="primary"):
            try:
                with st.spinner("Gemini is preparing your personalised plan..."):
                    st.session_state["recs"] = generate_recommendations(
                        st.session_state["resume_info"], st.session_state.get("match")
                    )
            except GeminiError as error:
                st.error(f"❌ {error}")

        if "recs" in st.session_state:
            r = st.session_state["recs"]
            if r["summary"]:
                card("Overall assessment", f"<p>{escape(r['summary'])}</p>")
            if r["strengths"]:
                card("Your strengths", chips(r["strengths"], "good"))

            st.markdown("### 📚 Skills to learn")
            for s in r["skills_to_learn"]:
                body = (
                    f"<p><b>Why:</b> {escape(str(s.get('reason', '')))}</p>"
                    f"<p><b>How:</b> {escape(str(s.get('how_to_learn', '')))}</p>"
                )
                card(str(s.get("skill") or "Skill"), body)

            st.markdown("### 🛠️ Project ideas")
            for p in r["project_ideas"]:
                techs = p.get("skills_used") or []
                body = f"<p>{escape(str(p.get('description', '')))}</p>{chips(techs if isinstance(techs, list) else [techs])}"
                card(str(p.get("title") or "Project"), body)

            st.markdown("### 📝 Resume improvement tips")
            tips = "".join(f"<li>{escape(t)}</li>" for t in r["resume_tips"])
            card("Tips", f"<ul>{tips}</ul>")
