"""Session-local dashboard theme for Streamlit controls and Plotly figures."""

import plotly.graph_objects as go
import streamlit as st


DARK = {
    "background": "#101822", "surface": "#172231", "foreground": "#E9F1FB",
    "muted": "#ADBACB", "border": "#314255", "accent": "#5CC7E8",
    "hover": "#26364A",
    "info": "#163349", "info-text": "#BDEBFF",
    "error": "#40232B", "error-text": "#FFD0D6",
    "warning": "#3B301C", "warning-text": "#FFE5A3",
    "success": "#18392E", "success-text": "#B8F2D5",
}
LIGHT = {
    "background": "#F3F6FA", "surface": "#FFFFFF", "foreground": "#16263B",
    "muted": "#53657A", "border": "#D5DFE9", "accent": "#087C9C",
    "hover": "#E6EDF5",
    "info": "#E5F3FC", "info-text": "#174A70",
    "error": "#FCE8EB", "error-text": "#8B2636",
    "warning": "#FFF3D6", "warning-text": "#704C08",
    "success": "#E2F5EA", "success-text": "#185B3A",
}


def apply_theme(dark: bool) -> None:
    """Apply the selected palette to controls, popovers and tabular content."""
    palette = DARK if dark else LIGHT
    variables = " ".join(f"--dashboard-{name}: {color};" for name, color in palette.items())
    # Alert backgrounds and text must switch together, independently of the
    # native Streamlit theme. Retain the semantic colors of each alert type.
    alert_styles = "\n".join(
        f'''
        .stApp [data-testid="stAlertContainer"]:has([data-testid="stAlertContent{kind}"]) {{
            background-color: var(--dashboard-{kind.lower()});
            color: var(--dashboard-{kind.lower()}-text);
            border: 1px solid var(--dashboard-border);
        }}
        .stApp [data-testid="stAlertContent{kind}"] :is(p, a, li, strong, code) {{
            color: var(--dashboard-{kind.lower()}-text);
        }}
        ''' for kind in ("Info", "Warning", "Error", "Success")
    )
    # Native Streamlit grids draw into canvas, so adapt their palette when the
    # in-app toggle differs from the native browser theme.
    native_dark = st.context.theme.type == "dark"
    grid_filter = "invert(1) hue-rotate(180deg)" if native_dark != dark else "none"
    st.html(f"""
        <style>
        :root {{ {variables} color-scheme: {"dark" if dark else "light"}; }}
        .stApp, [data-testid="stHeader"] {{
            background-color: var(--dashboard-background);
            color: var(--dashboard-foreground);
        }}
        .stApp :is(h1, h2, h3, h4, p, label, [role="tab"], [data-testid="stMetricValue"],
                      [data-testid="stWidgetLabel"], [data-testid="stMetricLabel"],
                      [data-testid="stHeader"] button) {{
            color: var(--dashboard-foreground);
        }}
        .stApp :is([data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p) {{
            color: var(--dashboard-muted);
        }}
        .stApp button[aria-label^="Help for"],
        .stApp button[aria-label^="Help for"] svg {{
            color: var(--dashboard-muted);
            opacity: 1;
        }}
        .stApp button[aria-label^="Help for"] svg {{
            stroke: var(--dashboard-muted) !important;
        }}
        {alert_styles}
        .stApp a {{ color: var(--dashboard-accent); }}
        .stApp [role="tab"][aria-selected="true"] p {{ color: var(--dashboard-accent); }}
        .stApp :is([data-testid="stVerticalBlock"], [data-testid="stDataFrame"],
                   [role="tablist"], hr) {{ border-color: var(--dashboard-border); }}
        .stApp :is([data-testid="stSelectbox"], [data-testid="stDateInput"]) [role="group"],
        .stApp [data-baseweb="select"] > div,
        .stApp [data-baseweb="input"],
        .stApp [data-testid="stBaseButton-secondary"] {{
            background-color: var(--dashboard-surface);
            color: var(--dashboard-foreground);
            border-color: var(--dashboard-border);
        }}
        .stApp :is([data-testid="stSelectbox"], [data-testid="stDateInput"]) :is(input, button, svg) {{
            color: var(--dashboard-foreground);
        }}
        .stApp :is([data-testid="stSelectbox"], [data-testid="stDateInput"]) :disabled {{
            color: var(--dashboard-muted);
        }}
        .stApp :is([data-testid="stSelectbox"], [data-testid="stDateInput"]) [role="group"]:focus-within {{
            border-color: var(--dashboard-accent);
        }}
        [data-testid="stSelectboxVirtualDropdown"],
        [data-baseweb="popover"]:has([role="option"]) {{
            background-color: var(--dashboard-surface);
            border-color: var(--dashboard-border);
            color: var(--dashboard-foreground);
        }}
        :is([data-testid="stSelectboxVirtualDropdown"], [data-baseweb="popover"]) [role="listbox"],
        :is([data-testid="stSelectboxVirtualDropdown"], [data-baseweb="popover"]) [role="option"] {{
            background-color: var(--dashboard-surface);
            color: var(--dashboard-foreground);
        }}
        :is([data-testid="stSelectboxVirtualDropdown"], [data-baseweb="popover"]) [role="option"]:is(
           :hover, :focus-visible, [aria-selected="true"], [data-focused="true"]
        ) {{ background-color: var(--dashboard-hover); }}
        .stApp [data-testid="stDataFrame"] canvas {{ filter: {grid_filter}; }}
        .stApp [data-testid="stDataFrame"] button {{ color: var(--dashboard-foreground); }}
        .stApp :is(table, th, td) {{
            border-color: var(--dashboard-border);
            color: var(--dashboard-foreground);
        }}
        .stApp th {{ background-color: var(--dashboard-surface); }}
        .stApp [data-testid="stMarkdownContainer"] code {{
            color: var(--dashboard-foreground);
            background-color: var(--dashboard-surface);
        }}
        </style>
        """)


def show_plotly_chart(figure: go.Figure, **kwargs) -> None:
    """Render chart backgrounds, labels and gridlines using the dashboard theme."""
    dark = st.session_state.get("dark_mode", False)
    palette = DARK if dark else LIGHT
    figure.update_layout(
        template="plotly_dark" if dark else "plotly_white",
        paper_bgcolor=palette["background"],
        plot_bgcolor=palette["background"],
        font={"color": palette["foreground"], "size": 12},
        hoverlabel={"bgcolor": palette["surface"], "font_color": palette["foreground"]},
    )
    figure.update_xaxes(gridcolor=palette["border"], zerolinecolor=palette["muted"])
    figure.update_yaxes(gridcolor=palette["border"], zerolinecolor=palette["muted"])
    st.plotly_chart(figure, theme=None, **kwargs)
