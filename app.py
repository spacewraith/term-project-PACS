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

with st.sidebar:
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

st.header(page)

if page == "login":
    render_login_ui()
if page == "signup":
    render_signup_ui()
if page == "list":
    render_dicom_list_ui()
if page == "detail":
    render_dicom_detail_ui()
if page == "upload":
    render_dicom_upload_ui()
if page == "admin":
    render_admin_ui()
    

