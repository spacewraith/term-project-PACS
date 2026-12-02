import re

import requests
import streamlit as st

from firebase_db import get_db, get_web_api_key

# ==========================================
# 동작 함수
# ==========================================

def handle_login_submit(email: str, password: str) -> None:
    """로그인 버튼 클릭 시 호출되는 함수

    1. email, password 빈칸 검사 + 이메일 형식 검사 (re 모듈)
    2. Firebase Authentication REST API로 로그인 요청 (requests 모듈)
       → 성공하면 응답 JSON의 "localId"가 uid
    3. Firestore users/{uid} 문서에서 display_name, role 조회
    4. st.session_state["user"] = {"uid", "email", "display_name", "role"} 저장
    5. st.session_state["page"] = "list" 로 변경 후 st.rerun() 호출
    6. 실패 시 에러 메시지 표시
    """
    email = email.strip()

    # 1. 유효성 검사
    if not email or not password:
        st.error("이메일과 비밀번호를 모두 입력해 주세요.")
        return
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        st.error("올바른 이메일 형식이 아닙니다.")
        return

    try:
        api_key = get_web_api_key()
    except (KeyError, FileNotFoundError):
        st.error("Firebase 설정(.streamlit/secrets.toml의 [firebase] web_api_key)이 없습니다.")
        return

    # 2. Firebase Authentication 로그인 요청 (REST API)
    try:
        res = requests.post(
            f"https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={api_key}",
            json={"email": email, "password": password, "returnSecureToken": True},
            timeout=10,
        )
    except requests.RequestException:
        st.error("서버에 연결할 수 없습니다. 네트워크를 확인해 주세요.")
        return

    data = res.json()

    # 6. 로그인 실패
    if res.status_code != 200:
        code = data.get("error", {}).get("message", "")
        if code.startswith("TOO_MANY_ATTEMPTS_TRY_LATER"):
            st.error("로그인 시도가 너무 많습니다. 잠시 후 다시 시도해 주세요.")
        elif code == "USER_DISABLED":
            st.error("비활성화된 계정입니다.")
        else:
            st.error("이메일 또는 비밀번호가 올바르지 않습니다.")
        return

    uid = data["localId"]

    # 3. Firestore users/{uid} 문서에서 display_name, role 조회
    try:
        user_doc = get_db().collection("users").document(uid).get()
    except Exception as e:
        st.error(f"데이터베이스에 연결할 수 없습니다: {e}")
        return

    if not user_doc.exists:
        st.error("사용자 정보가 데이터베이스에 없습니다. 관리자에게 문의해 주세요.")
        return
    profile = user_doc.to_dict()

    # 4. 세션에 사용자 정보 저장
    st.session_state["user"] = {
        "uid": uid,
        "email": data["email"],
        "display_name": profile.get("display_name", ""),
        "role": profile.get("role", "registrar"),
    }

    # 5. 목록 화면으로 이동
    st.session_state["page"] = "list"
    st.rerun()


def handle_go_to_signup() -> None:
    """회원가입 버튼 클릭 시 호출되는 함수"""
    st.session_state["page"] = "signup"
    st.rerun()


# ==========================================
# UI 외형 렌더링
# ==========================================

def render_login_ui(service_name: str = "흉부 X-ray 병변 주석 뷰어") -> None:

    _, center_col, _ = st.columns([1, 1.3, 1])

    with center_col:
        st.markdown(f'<div class="service-title">{service_name}</div>', unsafe_allow_html=True)

        with st.container(border=True):
            st.markdown('<div class="login-box-title">로그인</div>', unsafe_allow_html=True)

            flash = st.session_state.pop("flash", None)  # 회원가입 완료 등 이전 화면에서 넘어온 메시지
            if flash:
                st.success(flash)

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
