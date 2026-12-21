"""Render the shared analytical methodology and dashboard guide."""

from pathlib import Path

import streamlit as st


METHODOLOGY_PATH = Path(__file__).resolve().parents[2] / "docs" / "methodology.md"


def render_documentation() -> None:
    """Display one section of the repository methodology at a time."""
    introduction, *sections = METHODOLOGY_PATH.read_text(encoding="utf-8").split("\n## ")
    title, summary = introduction.split("\n", 1)
    st.subheader(title.removeprefix("# "))
    st.markdown(summary.strip())

    content = {}
    for section in sections:
        heading, body = section.split("\n", 1)
        content[heading] = body.strip()

    selected = st.radio(
        "Documentation section", list(content), horizontal=True,
        key="documentation_section",
    )
    with st.container(border=True):
        st.markdown(f"## {selected}\n\n{content[selected]}")
