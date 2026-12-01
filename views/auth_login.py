import streamlit as st
import re

# ==========================================
# 동작 함수 (구현필요)
# ==========================================

def handle_login_submit(email: str, password: str) -> None:
    """로그인 버튼 클릭 시 호출되는 함수

    [구현해야 할 내용]
    1. email, password 빈칸 검사 + 이메일 형식 검사 (re 모듈)
    2. Firebase Authentication REST API로 로그인 요청 (requests 모듈)
       POST https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key=웹API키
       body: {"email": email, "password": password, "returnSecureToken": True}
       → 성공하면 응답 JSON의 "localId"가 uid
    3. Firestore users/{uid} 문서에서 display_name, role 조회
    4. st.session_state["user"] = {"uid": ..., "email": ..., "display_name": ..., "role": ...} 저장
    5. st.session_state["page"] = "list" 로 변경 후 st.rerun() 호출
    6. 실패 시 st.error("이메일 또는 비밀번호가 올바르지 않습니다.") 표시
    """
    # TODO: 위 내용을 구현한 뒤 아래 줄을 지우세요.
    st.write(f"로그인 버튼 클릭: email={email}")


def handle_go_to_signup() -> None:
    """회원가입 버튼 클릭 시 호출되는 함수

    [구현해야 할 내용]
    1. st.session_state["page"] = "signup" 으로 변경
    2. st.rerun() 호출
    """
    # TODO: 위 내용을 구현한 뒤 아래 줄을 지우세요.
    st.write("회원가입 버튼 클릭")


# ==========================================
# UI 외형 렌더링
# ==========================================

def render_login_ui(service_name: str = "흉부 X-ray 병변 주석 뷰어") -> None:

    _, center_col, _ = st.columns([1, 1.3, 1])

    with center_col:
        st.markdown(f'<div class="service-title">{service_name}</div>', unsafe_allow_html=True)

        with st.container(border=True):
            st.markdown('<div class="login-box-title">로그인</div>', unsafe_allow_html=True)

            with st.form("login_form", border=False):
                email = st.text_input("이메일", placeholder="이메일", label_visibility="collapsed")
                password = st.text_input(
                    "비밀번호", type="password", placeholder="비밀번호", label_visibility="collapsed"
                )
                submitted = st.form_submit_button("로그인", type="primary", use_container_width=True)
            if submitted:
                handle_login_submit(email=email, password=password)

            if st.button("회원가입", type="tertiary", use_container_width=True, key="btn_go_signup"):
                handle_go_to_signup()
