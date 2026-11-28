import streamlit as st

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

page = st.session_state["page"]

st.header(page)