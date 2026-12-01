import streamlit as st

# ==========================================
# 동작 함수 (구현 필요)
# ==========================================

def handle_check_duplicate_email(email: str) -> None:
    """중복확인 버튼 클릭 시 호출되는 함수

    [구현해야 할 내용]
    1. email 입력 여부 및 이메일 형식 검증 (정규표현식을 사용하면됩니다. re모듈 사용법을 찾아보세요)
    2. Firebase Authentication에 같은 이메일이 있는지 확인
       firebase_admin.auth.get_user_by_email(email)
       → 있으면 사용자 반환, 없으면 auth.UserNotFoundError 발생
    3. 결과에 따라 st.success() 또는 st.error() 표시
    4. st.session_state["email_check"] = True/False 저장
       st.session_state["email_checked_value"] = 확인한 이메일 저장
       (중복확인 후 이메일을 바꾸면 다시 확인하게 하기 위함)
    """
    # TODO: 위 내용을 구현한 뒤 아래 줄을 지우세요.
    st.write(f"중복확인 버튼 클릭: email={email}")


def handle_signup_submit(email: str, display_name: str, password: str, password_confirm: str) -> None:
    """'회원 가입' 버튼 클릭 시 호출되는 함수

    [구현해야 할 내용]
    1. 이메일, 이름, 비밀번호, 비밀번호 확인 입력 여부 검사
    2. 비밀번호 6자 이상인지 확인 (Firebase 최소 길이)
    3. password == password_confirm 일치 여부 확인
    4. 중복확인 통과 여부 확인
       st.session_state["email_check"] 가 True 이고
       st.session_state["email_checked_value"] == email 인지
    5. Firebase Authentication에 계정 생성
       user = firebase_admin.auth.create_user(email=email, password=password)
    6. Firestore users/{user.uid} 문서 생성
       {"email": email, "display_name": display_name, "role": "registrar"}
       (첫 번째 가입자는 "admin"으로 만들면 관리자 계정을 따로 만들 필요가 없음)
    7. 완료 메시지 표시 후 st.session_state["page"] = "login", st.rerun()
    """
    # TODO: 위 내용을 구현한 뒤 아래 줄을 지우세요.
    st.write(f"회원 가입 버튼 클릭: email={email}, 이름={display_name}")


def handle_go_to_login() -> None:
    """'로그인 화면으로' 버튼 클릭 시 호출되는 함수

    [구현해야 할 내용]
    1. st.session_state["page"] = "login" 으로 변경
    2. st.rerun() 호출
    """
    # TODO: 위 내용을 구현한 뒤 아래 줄을 지우세요.
    st.write("로그인 화면으로 버튼 클릭")


# ==========================================
# UI 외형 렌더링
# ==========================================

def render_signup_ui(service_name: str = "회원가입"):
    _, center_col, _ = st.columns([1, 1.35, 1])

    with center_col:
        st.markdown(f'<div class="service-title">{service_name}</div>', unsafe_allow_html=True)

        with st.container(border=True):
            email_col, dup_col = st.columns([3.2, 1], vertical_alignment="center")
            with email_col:
                email = st.text_input("가입 이메일", placeholder="가입 이메일", label_visibility="collapsed")
            with dup_col:
                dup_clicked = st.button("중복확인", use_container_width=True, key="btn_dup_email")
            if dup_clicked:  # 결과 메시지가 좁은 칸이 아니라 이메일 아래에 보이도록 밖에서 호출
                handle_check_duplicate_email(email=email)

            display_name = st.text_input("이름", placeholder="이름", label_visibility="collapsed")
            password = st.text_input(
                "비밀 번호", type="password", placeholder="비밀 번호 (6자 이상)", label_visibility="collapsed"
            )
            password_confirm = st.text_input(
                "비밀번호 확인", type="password", placeholder="비밀번호 확인", label_visibility="collapsed"
            )

            if st.button("회원 가입", type="primary", use_container_width=True, key="btn_signup_submit"):
                handle_signup_submit(email, display_name, password, password_confirm)

            if st.button("로그인 화면으로", type="tertiary", use_container_width=True, key="btn_back_login"):
                handle_go_to_login()
