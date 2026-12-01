import re

import requests
import streamlit as st

# ==========================================
# 동작 함수
# ==========================================

def handle_login_submit(email: str, password: str) -> None:
    """
    로그인 버튼 클릭 시 호출되는 함수

    다음과 같은 내용을 구현해 주세요.
    1. email, password 유효성 검사(빈칸 등)  
    2. Firebase Authentication으로 로그인 요청
    3. 로그인 성공 시 st.session_state["user"]에 사용자 정보 저장,
       st.session_state["page"] = "list"로 변경 후 st.rerun() 호출
    4. 로그인 실패 시 에러 메시지 표시

    Function called when the login button is clicked

    Please implement the following:
    1. Validate the email and password (e.g., check for empty fields).
    2. Request a login using Firebase Authentication.
    3. Upon successful login, store the user information in `st.session_state["user"]`, set `st.session_state["page"]` to `"list"`, and call `st.rerun()`.
    4. Display an error message if the login fails.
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
        api_key = st.secrets["firebase"]["api_key"]
    except (KeyError, FileNotFoundError):
        st.error("Firebase 설정(.streamlit/secrets.toml의 [firebase] api_key)이 없습니다.")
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

    # 4. 로그인 실패
    if res.status_code != 200:
        code = data.get("error", {}).get("message", "")
        messages = {
            "INVALID_LOGIN_CREDENTIALS": "이메일 또는 비밀번호가 올바르지 않습니다.",
            "INVALID_PASSWORD": "이메일 또는 비밀번호가 올바르지 않습니다.",
            "EMAIL_NOT_FOUND": "이메일 또는 비밀번호가 올바르지 않습니다.",
            "USER_DISABLED": "비활성화된 계정입니다.",
        }
        if code.startswith("TOO_MANY_ATTEMPTS_TRY_LATER"):
            st.error("로그인 시도가 너무 많습니다. 잠시 후 다시 시도해 주세요.")
        else:
            st.error(messages.get(code, f"로그인에 실패했습니다. ({code})"))
        return

    # 3. 로그인 성공
    st.session_state["user"] = {
        "uid": data["localId"],
        "email": data["email"],
        "id_token": data["idToken"],
        "refresh_token": data["refreshToken"],
    }
    st.session_state["page"] = "list"
    st.rerun()

def handle_go_to_signup() -> None:
    """
    회원가입 버튼 클릭 시 호출되는 함수

    다음과 같은 내용을 구현해 주세요
    1. st.session_state["page"] = "signup"으로 변경
    2. st.rerun() 호출

    Function called when the sign-up button is clicked

    Please implement the following:
    1. Set `st.session_state["page"]` to `"signup"`
    2. Call `st.rerun()`
    """
    st.session_state["page"] = "signup"
    st.rerun()


# ==========================================
# UI 외형 렌더링
# ==========================================

def render_login_ui(service_name: str = "로그인") -> None:

    _, center_col, _ = st.columns([1, 1.3, 1])

    with center_col:
        st.markdown(f'<div class="service-title">{service_name}</div>', unsafe_allow_html=True)

        with st.container(border=True):
            st.markdown('<div class="login-box-title">로그인</div>', unsafe_allow_html=True)

            email = st.text_input(
                "이메일",
                placeholder="이메일",
                label_visibility="collapsed",
            )
            password = st.text_input(
                "비밀번호",
                type="password",
                placeholder="비밀번호",
                label_visibility="collapsed",
            )

            st.markdown('<div class="green-btn-marker"></div>', unsafe_allow_html=True)
            if st.button("로그인 버튼", use_container_width=True, key="btn_login_submit"):
                handle_login_submit(email=email, password=password)

            st.markdown("<div style='height: 0.4rem;'></div>", unsafe_allow_html=True)
            if st.button("회원가입", type="tertiary", use_container_width=True, key="btn_go_signup"):
                handle_go_to_signup()