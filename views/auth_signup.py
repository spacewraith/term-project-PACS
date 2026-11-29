import streamlit as st

# ==========================================
# 동작 함수(구현해야 함)
# ==========================================

def handle_check_duplicate_email(email: str) -> None:
    """
    중복확인 버튼을 클릭 시 호출되는 함수

    다음과 같은 내용을 구현해 주세요
    1. email 입력 여부 및 이메일 형식 검증(정규표현식을 쓰면 됩니다. 사용법을 모르면 re모듈 사용법을 검색해주세요.)
    2. Firebase에 중복 이메일 존재 여부 검사
    3. 중복 여부에 따라 st.success() 또는 st.error() 사용
       st.session_state["email_check"] = Ture/False로 상태 저장

    Function called when the 'Check for Duplicates' button is clicked.

    Please implement the following:
    1. Verify that an email has been entered and that it follows a valid email format (you may use regular expressions; if you are unsure how, please look up the `re` module).
    2. Check Firebase to see if the email already exists.
    3. Use `st.success()` or `st.error()` based on whether a duplicate was found.
       Store the result in `st.session_state["email_check"]` (as `True` or `False`).
    """
    pass

def handle_signup_submit(email: str, password: str, password_confirm: str) -> None:
    """'회원 가입' 버튼 클릭 시 호출되는 함수

    다음과 같은 내용을 구현해 주세요
    1. 이메일, 비밀번호, 비밀번호 확인 입력 여부 검사
    2. password == password_confirm 일치 여부 확인
    3. 중복확인 통과 여부 확인
    4. Firebase Auth에 계정 생성 및 Firestore에 기본 사용자 프로필 문서 생성
    5. 완료 후 안내 메시지 출력 및 로그인 화면("login")으로 이동

    Function called when the 'Sign Up' button is clicked

    Please implement the following:
    1. Verify that the email, password, and password confirmation fields have been filled in.
    2. Check that the password matches the password confirmation.
    3. Confirm that the duplicate check (for the email/ID) has been passed.
    4. Create an account in Firebase Auth and generate a basic user profile document in Firestore.
    5. Upon completion, display a notification message and navigate to the login screen ("login").
    """
    pass


# ==========================================
# UI 외형 렌더링
# ==========================================

def render_signup_ui(service_name: str = "회원가입"):
    _, center_col, _ = st.columns([1, 1.35, 1])

    with center_col:
        st.markdown(f'<div class="service-title">{service_name}</div>', unsafe_allow_html=True)

        with st.container(border=True):
            st.markdown("<div style='height: 0.5rem;'></div>", unsafe_allow_html=True)

            email_col, dup_col = st.columns([3.2, 1], vertical_alignment="center")
            with email_col:
                email = st.text_input(
                    "가입 이메일",
                    placeholder="가입 이메일",
                    label_visibility="collapsed",
                )
            with dup_col:
                if st.button("중복확인", use_container_width=True, key="btn_dup_email"):
                    # handle_check_duplicate_email(email=email)
                    st.write("중복 확인 버튼 클릭")
            
            password = st.text_input(
                "비밀 번호",
                type="password",
                placeholder="비밀 번호",
                label_visibility="collapsed",
            )

            password_confirm = st.text_input(
                "비밀번호 확인",
                type="password",
                placeholder="비밀번호 확인",
                label_visibility="collapsed",
            )

            st.markdown("<div style='height: 0.3rem;'></div>", unsafe_allow_html=True)
            st.markdown('<div class="signup-green-btn"></div>', unsafe_allow_html=True)
            if st.button("회원 가입", use_container_width=True, key="btn_signup_submit"):
                # handle_signup_submit(email, password, password_confirm)
                st.write("회원 가입 버튼 클릭")

            st.markdown("<div style='height: 0.8rem;'></div>", unsafe_allow_html=True)  