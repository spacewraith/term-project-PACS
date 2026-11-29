import streamlit as st

# ==========================================
# 동작 함수
# ==========================================

def handle_login_submin(email: str, password: str) -> None:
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

    pass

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
    pass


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
                #handle_login_submit(email=email, password=password)
                st.write("로그인 버튼 클릭")

            st.markdown("<div style='height: 0.4rem;'></div>", unsafe_allow_html=True)
            if st.button("회원가입", type="tertiary", use_container_width=True, key="btn_go_signup"):
                #handle_go_to_signup()
                st.write("회원가입 버튼 클릭")