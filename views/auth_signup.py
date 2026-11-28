import streamlit as st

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
                st.write("회원 가입 버튼 클릭")

            st.markdown("<div style='height: 0.8rem;'></div>", unsafe_allow_html=True)  