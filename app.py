from pathlib import Path

import streamlit as st

from views.auth_login import render_login_ui
from views.auth_signup import render_signup_ui
from views.dicom_list import render_dicom_list_ui
from views.dicom_detail import render_dicom_detail_ui
from views.dicom_upload import render_dicom_upload_ui
from views.admin import render_admin_ui

# 프로그램 시작점
# page의 값에 따라 다른 화면을 불러온다.
#
# starting point of service
# Loads a different page based on the value of 'page'


st.set_page_config(page_title="PACS", layout="wide")

if "page" not in st.session_state:
    st.session_state["page"] = "login"

PAGES = {
    "login": ("로그인 화면", render_login_ui),
    "signup": ("회원가입 화면", render_signup_ui),
    "list": ("영상 리스트", render_dicom_list_ui),
    "detail": ("영상 상세", render_dicom_detail_ui),
    "upload": ("DICOM 등록", render_dicom_upload_ui),
    "admin": ("관리", render_admin_ui),
}

# TODO(로그인 구현 후): 로그인하지 않은 사용자는 login/signup 화면만 보이게 하고,
#   역할별 접근 제한을 추가하세요.
#   - upload: registrar, admin
#   - admin : admin

with st.sidebar:
    user = st.session_state.get("user")
    if user:
        st.markdown(f"**{user.get('display_name', '')}**")
        st.caption(f"{user.get('email', '')} · {user.get('role', '')}")
        st.divider()
    
    st.caption("화면 이동 (개발용)")
    if st.button("로그인 화면", use_container_width=True):
        st.session_state["page"] = "login"
        st.rerun()
    if st.button("회원가입 화면", use_container_width=True):
        st.session_state["page"] = "signup"
        st.rerun()
    if st.button("영상 리스트", use_container_width=True):
        st.session_state["page"] = "list"
        st.rerun()
    if st.button("영상 상세", use_container_width=True):
        st.session_state["page"] = "detail"
        st.rerun()
    if st.button("영상 등록", use_container_width=True):
        st.session_state["page"] = "upload"
        st.rerun()
    if st.button("관리자 페이지", use_container_width=True):
        st.session_state["page"] = "admin"
        st.rerun()

page = st.session_state["page"]

PAGES.get(page, PAGES["login"])[1]()
    

