import re

import streamlit as st

from firebase_rest import FirebaseError, delete_account, query_docs, set_doc, sign_up

EMAIL_PATTERN = r"[^@\s]+@[^@\s]+\.[^@\s]+"

# ==========================================
# 동작 함수
# ==========================================

def handle_check_duplicate_email(email: str) -> None:
    """중복확인 버튼 클릭 시 호출되는 함수

    1. email 입력 여부 및 이메일 형식 검증 (re 모듈)
    2. Firestore users 컬렉션에 같은 이메일이 있는지 확인
       (이 프로젝트는 Firebase 이메일 열거 보호가 켜져 있어 Auth API로는 확인 불가.
        가입 시 Auth 의 EMAIL_EXISTS 오류로 한 번 더 막음)
    3. 결과에 따라 st.success() 또는 st.error() 표시
    4. st.session_state["email_check"], ["email_checked_value"] 저장
    """
    email = email.strip()
    st.session_state["email_check"] = False
    st.session_state["email_checked_value"] = email

    if not email:
        st.error("이메일을 입력해 주세요.")
        return
    if not re.fullmatch(EMAIL_PATTERN, email):
        st.error("올바른 이메일 형식이 아닙니다.")
        return

    try:
        exists = bool(query_docs("users", "email", "==", email, limit=1))
    except (FirebaseError, KeyError) as e:
        st.error(f"중복 확인 중 오류가 발생했습니다: {e}")
        return

    if exists:
        st.error("이미 가입된 이메일입니다.")
    else:
        st.session_state["email_check"] = True
        st.success("사용 가능한 이메일입니다.")


def handle_signup_submit(email: str, display_name: str, password: str, password_confirm: str) -> None:
    """'회원 가입' 버튼 클릭 시 호출되는 함수

    1. 입력 여부 / 이메일 형식 검사
    2. 비밀번호 6자 이상 확인 (Firebase 최소 길이)
    3. 비밀번호 일치 확인
    4. 중복확인 통과 여부 확인
    5. Firebase Authentication 에 계정 생성 (REST signUp)
    6. Firestore users/{uid} 문서 생성 (첫 번째 가입자는 admin, 이후 registrar)
       실패하면 방금 만든 Auth 계정 삭제(롤백)
    7. 완료 메시지 표시 후 로그인 화면으로 이동
    """
    email = email.strip()
    display_name = display_name.strip()

    # 1. 입력 여부
    if not email or not display_name or not password or not password_confirm:
        st.error("모든 항목을 입력해 주세요.")
        return
    if not re.fullmatch(EMAIL_PATTERN, email):
        st.error("올바른 이메일 형식이 아닙니다.")
        return

    # 2. 비밀번호 길이
    if len(password) < 6:
        st.error("비밀번호는 6자 이상이어야 합니다.")
        return

    # 3. 비밀번호 일치
    if password != password_confirm:
        st.error("비밀번호가 일치하지 않습니다.")
        return

    # 4. 중복확인 통과 여부 (확인 후 이메일을 바꿨다면 다시 확인)
    if not st.session_state.get("email_check") or st.session_state.get("email_checked_value") != email:
        st.error("이메일 중복확인을 해 주세요.")
        return

    # 5. Firebase Authentication 계정 생성
    try:
        data = sign_up(email, password)
    except FirebaseError as e:
        if e.code == "EMAIL_EXISTS":
            st.session_state["email_check"] = False
            st.error("이미 가입된 이메일입니다.")
        elif e.code.startswith("WEAK_PASSWORD"):
            st.error("비밀번호는 6자 이상이어야 합니다.")
        elif e.code == "NETWORK_ERROR":
            st.error(str(e))
        else:
            st.error(f"계정 생성 중 오류가 발생했습니다: {e}")
        return
    except KeyError:
        st.error("Firebase 설정(.streamlit/secrets.toml의 [firebase])이 없습니다.")
        return

    uid, id_token = data["localId"], data["idToken"]

    # 6. Firestore users/{uid} 문서 생성
    try:
        is_first_user = not query_docs("users", limit=1, id_token=id_token)
        role = "admin" if is_first_user else "registrar"
        set_doc("users", uid, {"email": email, "display_name": display_name, "role": role}, id_token)
    except (FirebaseError, KeyError) as e:
        # DB 저장에 실패하면 로그인할 수 없는 계정이 남지 않도록 Auth 계정도 삭제
        try:
            delete_account(id_token)
        except FirebaseError:
            pass
        st.error(f"사용자 정보 저장 중 오류가 발생했습니다: {e}")
        return

    # 7. 완료 → 로그인 화면으로 (메시지는 로그인 화면에서 표시)
    st.session_state.pop("email_check", None)
    st.session_state.pop("email_checked_value", None)
    st.session_state["flash"] = f"회원가입이 완료되었습니다. ({'관리자' if role == 'admin' else '등록자'} 권한) 로그인해 주세요."
    st.session_state["page"] = "login"
    st.rerun()


def handle_go_to_login() -> None:
    """'로그인 화면으로' 버튼 클릭 시 호출되는 함수"""
    st.session_state["page"] = "login"
    st.rerun()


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
