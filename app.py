from pathlib import Path

import streamlit as st

from views.admin import render_admin_ui
from views.auth_login import render_login_ui
from views.auth_signup import render_signup_ui
from views.dicom_detail import render_dicom_detail_ui
from views.dicom_list import render_dicom_list_ui
from views.dicom_upload import render_dicom_upload_ui

# 프로그램 시작점
# page의 값에 따라 다른 화면을 불러온다.
#
# starting point of service
# Loads a different page based on the value of 'page'

st.set_page_config(page_title="PACS · 흉부 X-ray 병변 주석 뷰어", page_icon="🩻", layout="wide")

# 공통 스타일
css_path = Path(__file__).parent / "styles" / "style.css"
if css_path.exists():
    st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)

if "page" not in st.session_state:
    st.session_state["page"] = "login"

PAGES = {
    "login": render_login_ui,
    "signup": render_signup_ui,
    "list": render_dicom_list_ui,
    "detail": render_dicom_detail_ui,
    "upload": render_dicom_upload_ui,
    "admin": render_admin_ui,
}

# 페이지별 접근 가능한 역할 (None = 로그인 전에만 보이는 페이지)
PAGE_ACCESS = {
    "login": None,
    "signup": None,
    "list": {"registrar", "reviewer", "admin"},
    "detail": {"registrar", "reviewer", "admin"},
    "upload": {"registrar", "admin"},
    "admin": {"admin"},
}

# 사이드바 메뉴 (상세 화면은 리스트에서 들어가므로 메뉴에 없음)
NAV = [
    ("📋  영상 리스트", "list"),
    ("⬆️  DICOM 등록", "upload"),
    ("⚙️  관리", "admin"),
]
ROLE_LABELS = {"admin": "관리자", "reviewer": "검토자", "registrar": "등록자"}

# ------------------------------------------
# 접근 제어
# ------------------------------------------
user = st.session_state.get("user")
page = st.session_state["page"]
if page not in PAGES:
    page = "login"

if user is None:
    # 로그인 전: login / signup 만 허용
    if PAGE_ACCESS.get(page) is not None:
        page = "login"
else:
    # 로그인 후: login / signup 에 가면 리스트로, 권한 없는 페이지도 리스트로
    allowed = PAGE_ACCESS.get(page)
    if allowed is None or user.get("role") not in allowed:
        page = "list"
st.session_state["page"] = page

# ------------------------------------------
# 사이드바
# ------------------------------------------
if user is None:
    # 로그인 전에는 사이드바 숨김
    st.markdown(
        "<style>[data-testid='stSidebar'], [data-testid='stSidebarCollapsedControl'] {display: none;}</style>",
        unsafe_allow_html=True,
    )
else:
    with st.sidebar:
        st.markdown(
            '<div class="sidebar-brand">🩻 <span>PACS</span></div>'
            '<div class="sidebar-sub">흉부 X-ray 병변 주석 뷰어</div>',
            unsafe_allow_html=True,
        )
        role = user.get("role", "")
        st.markdown(
            f'<div class="user-card">'
            f'<div class="user-name">{user.get("display_name", "")}</div>'
            f'<div class="user-email">{user.get("email", "")}</div>'
            f'<span class="role-badge role-{role}">{ROLE_LABELS.get(role, role)}</span>'
            f"</div>",
            unsafe_allow_html=True,
        )

        for label, target in NAV:
            if role in PAGE_ACCESS[target]:
                current = page == target or (target == "list" and page == "detail")
                if st.button(label, use_container_width=True, key=f"nav_{target}",
                             type="primary" if current else "secondary"):
                    st.session_state["page"] = target
                    st.rerun()

        st.divider()
        if st.button("로그아웃", use_container_width=True, key="nav_logout"):
            st.session_state.clear()
            st.session_state["page"] = "login"
            st.rerun()

PAGES[page]()
