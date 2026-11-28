import streamlit as st

# ==========================================
# UI 외형 렌더링
# ==========================================

def render_login_ui(service_name: str = "서비스 이름") -> None:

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