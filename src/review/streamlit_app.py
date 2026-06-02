"""Streamlit-based human review dashboard.

Run with: streamlit run src/review/streamlit_app.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

# Make the project root importable
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st

from src.storage import database as db


REVIEW_CHECKLIST = {
    "Data accuracy": [
        "Key prices match the source data or generated dataset",
        "Timestamps and market labels are clear",
        "Data limitations are explicit",
    ],
    "Analysis quality": [
        "Signal severity is reasonable",
        "Commercial implications are proportional to the evidence",
        "No investment recommendations are included",
    ],
    "Audience readiness": [
        "The note is concise enough for the target audience",
        "External-facing text avoids internal or proprietary context",
        "Recommended follow-up is actionable",
    ],
}


st.set_page_config(
    page_title="enspired Market Intel — Review",
    page_icon="⚡",
    layout="wide",
)


@st.cache_resource
def init_db_once():
    db.init_db()
    return True


init_db_once()


st.title("⚡ enspired — Market Intelligence Review")
st.caption("Human-in-the-loop review dashboard for AI-generated market notes")

# ── Sidebar ──
st.sidebar.header("Filters")
note_type = st.sidebar.selectbox(
    "Note type", ["daily", "weekly", "alert_spike", "alert_negative", "linkedin"]
)
status_filter = st.sidebar.selectbox(
    "Status", ["draft", "in_review", "approved", "rejected", "published"], index=0
)

st.sidebar.markdown("---")
st.sidebar.markdown("**Reviewer:**")
reviewer = st.sidebar.text_input("Your name", value=os.environ.get("USER", "analyst"))


# ── List notes ──
try:
    with db.get_session() as session:
        notes = (
            session.query(db.NoteRow)
            .filter(db.NoteRow.note_type == note_type, db.NoteRow.status == status_filter)
            .order_by(db.NoteRow.created_at.desc())
            .limit(20)
            .all()
        )
except Exception as e:
    st.error(f"Database error: {e}")
    notes = []


if not notes:
    st.info(f"No notes found with status='{status_filter}' and type='{note_type}'.")
    st.markdown("**Run the pipeline first:**")
    st.code("python3 scripts/run_daily.py --mock --no-llm", language="bash")
    st.stop()


# ── Note selector ──
note_options = {
    f"#{n.id} — {n.note_date} — {n.note_type} ({n.status})": n
    for n in notes
}
selected_label = st.selectbox("Select a note to review", list(note_options.keys()))
selected = note_options[selected_label]

# ── Display ──
col1, col2 = st.columns([3, 1])

with col1:
    st.subheader(f"Note #{selected.id}")
    st.markdown(
        f"**Date:** {selected.note_date}  \n"
        f"**Type:** `{selected.note_type}`  \n"
        f"**Markets:** {', '.join(selected.markets or [])}  \n"
        f"**Confidence:** `{selected.confidence}`"
    )
    st.markdown("---")
    st.text_area(
        "Note content (editable)",
        value=selected.content,
        height=500,
        key=f"content_{selected.id}",
    )
    st.text_area(
        "Reviewer notes",
        value=selected.reviewer_notes or "",
        key=f"notes_{selected.id}",
    )

with col2:
    st.subheader("Approval")
    action = st.radio(
        "Decision",
        ["approve", "approve_with_edits", "reject"],
        key=f"action_{selected.id}",
    )

    checklist_values = []
    with st.expander("Reviewer checklist", expanded=action != "reject"):
        for section, items in REVIEW_CHECKLIST.items():
            st.markdown(f"**{section}**")
            for item in items:
                checklist_values.append(st.checkbox(item, key=f"check_{selected.id}_{item}"))

    checklist_complete = all(checklist_values)
    if action != "reject" and not checklist_complete:
        st.caption("Complete the checklist before approving this note.")

    can_submit = action == "reject" or checklist_complete
    if st.button("Submit decision", type="primary", use_container_width=True, disabled=not can_submit):
        try:
            with db.get_session() as session:
                if action == "approve":
                    new_status = "approved"
                elif action == "approve_with_edits":
                    new_status = "approved"
                else:
                    new_status = "rejected"
                db.update_note_status(
                    session, selected.id, new_status, reviewer,
                    notes=st.session_state.get(f"notes_{selected.id}", ""),
                    content=st.session_state.get(f"content_{selected.id}", selected.content),
                )
            st.success(f"Note #{selected.id} → {new_status}")
            st.rerun()
        except Exception as e:
            st.error(f"Update failed: {e}")

    st.markdown("---")
    st.subheader("Linked signals")
    if selected.linked_signals:
        st.json(list(selected.linked_signals))
    else:
        st.caption("None")

    st.subheader("Data limitations")
    st.caption(selected.data_limitations or "—")

# ── Stats sidebar ──
st.sidebar.markdown("---")
st.sidebar.markdown("**Pipeline stats**")
try:
    with db.get_session() as session:
        n_drafts = session.query(db.NoteRow).filter_by(status="draft").count()
        n_approved = session.query(db.NoteRow).filter_by(status="approved").count()
        n_published = session.query(db.NoteRow).filter_by(status="published").count()
        n_signals = session.query(db.SignalRow).count()
    st.sidebar.metric("Drafts", n_drafts)
    st.sidebar.metric("Approved", n_approved)
    st.sidebar.metric("Published", n_published)
    st.sidebar.metric("Total signals stored", n_signals)
except Exception:
    pass
