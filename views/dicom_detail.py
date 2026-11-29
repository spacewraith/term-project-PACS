import streamlit as st



# ==========================================
# UI 외형 렌더링
# ==========================================

def render_dicom_detail_ui() -> None:
    st.markdown('<div class="detail-page-title">영상 상세 페이지</div>', unsafe_allow_html=True)

    tool_col, viewer_col, info_col = st.columns([1.0, 2.6, 1.25], gap="medium")

    # 좌측: 도구 선택 영역
    with tool_col:
        with st.container(border=True):
            st.markdown("<div style='font-weight:700; margin-bottom:0.4rem;'>도구 선택 영역</div>", unsafe_allow_html=True)

            tools = [
                ("🔍 확대/축소", "zoom"),
                ("✋ 화면 이동", "pan"),
                ("📏 길이 측정", "measure"),
                ("☀️ 밝기 조절", "brightness"),
                ("◑ 대비 조절", "contrast"),
                ("🔄 대칭/회전", "transform"),
                ("🪟 window 표시", "window"),
                ("✏️ 그리기", "draw"),
            ]
            for label, tool_key in tools:
                if st.button(label, use_container_width=True, key=f"tool_{tool_key}"):
                    st.write(f"{tool_key} 버튼 클릭")
                    #handle_select_tool(tool_name=tool_key)

    # 중앙: 영상 표시 화면
    with viewer_col:
        with st.container(border=True, height=560):
            st.markdown(
                "<div style='height: 100%; display: flex; align-items: center; justify-content: center; font-size: 1.3rem; font-weight: 600;'>영상 표시 화면</div>",
                unsafe_allow_html=True,
            )
            st.image("images/sample_image.jpg", caption="샘플 이미지", width=400) 
            #render_image_viewer_canvas(active_tool=st.session_state.get("active_tool"))

    # 우측: 상단 환자 정보 표시 영역 / 하단 판독문 표시/작성 영역 + 저장 버튼
    with info_col:
        with st.container(border=True):
            st.markdown('<div class="detail-heading">환자 정보 표시 영역</div>', unsafe_allow_html=True)
            #render_patient_info_panel()

        st.markdown("<div style='height: 0.8rem;'></div>", unsafe_allow_html=True)

        with st.container(border=True):
            st.markdown('<div class="detail-heading">판독문 표시/작성 영역</div>', unsafe_allow_html=True)
            report_text = st.text_area(
                "판독문 작성",
                height=160,
                placeholder="판독문을 입력하세요",
                label_visibility="collapsed",
            )
            st.markdown('<div class="save-green-btn"></div>', unsafe_allow_html=True)
            if st.button("저장 버튼", use_container_width=True, key="btn_save_report"):
                st.write("판독문 저장 버튼 클릭")
                #handle_save_report(report_text=report_text)