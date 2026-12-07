import streamlit as st
from config import COLORS


def inject_custom_css() -> None:
    st.markdown(
        f"""
        <style>
        .stApp {{
            background-color: {COLORS["background"]};
            color: {COLORS["text"]};
        }}
        .block-container {{
            padding-top: 1.2rem;
            padding-bottom: 1.5rem;
            max-width: 1480px;
        }}
        /* Dark Navy Sidebar matching Atelier Tea */
        section[data-testid="stSidebar"] {{
            background: linear-gradient(180deg, #0F1E36 0%, #0A1526 100%);
            border-right: none;
        }}
        section[data-testid="stSidebar"] * {{
            color: #E2E8F0;
        }}
        section[data-testid="stSidebar"] .stButton > button {{
            background-color: transparent;
            color: #CBD5E1;
            border: 1px solid rgba(255, 255, 255, 0.08);
            border-radius: 10px;
            text-align: left;
            font-weight: 500;
            padding: 0.55rem 0.9rem;
            transition: all 0.15s ease;
        }}
        section[data-testid="stSidebar"] .stButton > button:hover {{
            background-color: rgba(255, 255, 255, 0.08);
            color: #FFFFFF;
            border-color: rgba(230, 201, 140, 0.35);
        }}
        section[data-testid="stSidebar"] .stButton > button[kind="primary"] {{
            background: linear-gradient(90deg, #E6C98C 0%, #C59B56 100%) !important;
            color: #0F1E36 !important;
            font-weight: 700 !important;
            border: none !important;
            box-shadow: 0 4px 12px rgba(197, 155, 86, 0.3);
        }}
        /* Top Taskbar */
        .topbar-brand {{
            text-align: center;
            line-height: 1.15;
        }}
        .topbar-brand-title {{
            font-family: Georgia, serif;
            font-size: 22px;
            font-weight: 700;
            color: {COLORS["primary"]};
        }}
        .topbar-brand-sub {{
            font-size: 9px;
            letter-spacing: 2px;
            color: {COLORS["gold"]};
            font-weight: 600;
        }}
        .avatar-chip {{
            display: flex;
            align-items: center;
            justify-content: flex-end;
            gap: 10px;
        }}
        .avatar-circle {{
            width: 36px;
            height: 36px;
            border-radius: 50%;
            background: linear-gradient(135deg, #D9B97A 0%, #B88B44 100%);
            color: #FFFFFF;
            font-weight: 700;
            font-size: 13px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
        }}
        .avatar-meta {{
            text-align: left;
            line-height: 1.2;
        }}
        .avatar-name {{
            font-size: 13px;
            font-weight: 600;
            color: {COLORS["text"]};
        }}
        .avatar-role {{
            font-size: 11px;
            color: #64748B;
        }}
        /* Product Cards */
        .pos-title {{
            font-weight: 600;
            font-size: 14px;
            color: {COLORS["text"]};
            margin-top: 6px;
            margin-bottom: 2px;
            line-height: 1.3;
            min-height: 36px;
        }}
        .pos-price {{
            font-weight: 700;
            font-size: 14px;
            color: #B47B2B;
        }}
        .badge-pill {{
            display: inline-block;
            font-size: 10px;
            font-weight: 600;
            padding: 2px 7px;
            border-radius: 999px;
            margin-right: 4px;
        }}
        .badge-active {{
            background-color: #DCFCE7;
            color: {COLORS["success"]};
        }}
        .badge-inactive {{
            background-color: #FEE2E2;
            color: {COLORS["danger"]};
        }}
        .badge-highlight {{
            background-color: #FEF3C7;
            color: #92400E;
        }}
        /* KPI Cards */
        .kpi-card {{
            background-color: {COLORS["white"]};
            border: 1px solid #E5E7EB;
            border-radius: 12px;
            padding: 16px;
            box-shadow: 0 1px 3px rgba(15, 30, 54, 0.04);
        }}
        .kpi-label {{
            font-size: 13px;
            color: #64748B;
            font-weight: 500;
        }}
        .kpi-value {{
            font-size: 22px;
            font-weight: 700;
            color: {COLORS["primary"]};
            margin-top: 4px;
        }}
        /* Primary action buttons -> Navy */
        .stButton > button[kind="primary"] {{
            background-color: {COLORS["primary"]};
            color: #FFFFFF;
            border-radius: 10px;
            border: none;
            font-weight: 600;
        }}
        .stButton > button[kind="primary"]:hover {{
            background-color: #1A3154;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )
