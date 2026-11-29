import streamlit as st

# ==========================================
# 동작 함수 (구현 필요)
# ==========================================

def handle_select_tool(tool_name: str) -> None:
    """좌측 도구 선택 영역에서 아이콘/버튼 클릭 시 호출되는 함수입니다.

    [구현해야 할 내용]
    1. 선택된 도구(확대/축소, 화면 이동, 길이 측정, 밝기 조절, 대비 조절,
       대칭/회전, window 표시, 그리기 등)를 st.session_state["active_tool"]에 저장
    2. 도구별 추가 파라미터(회전 각도, 밝기/대비 값, Window Preset 등) 상태 초기화 또는 갱신
    """
    pass


def render_image_viewer_canvas(active_tool: str | None) -> None:
    """중앙 '영상 표시 화면'에 DICOM 영상 및 조작/측정/그리기 결과를 렌더링하는 함수입니다.

    [구현해야 할 내용]
    1. 선택된 DICOM 영상 데이터 로드(pydicom) 및 슬라이스 선택
    2. OpenCV(cv2)/NumPy로 Windowing, 밝기/대비, 대칭/회전 등 영상 조작 적용
    3. 길이 측정(PixelSpacing 기반 거리 계산), 그리기, 확대/이동 인터랙션 반영
    4. 최종 영상 화면 출력(st.image())
    """
    pass


def render_patient_info_panel() -> None:
    """우측 상단 '환자 정보 표시 영역'을 렌더링하는 함수입니다.

    [구현해야 할 내용]
    1. 현재 선택된 DICOM의 환자 ID, 이름, 성별/나이, 검사일, 모달리티, 촬영 부위 등 표시
    """
    pass


def handle_save_report(report_text: str) -> None:
    """우측 하단 판독문 영역의 '저장 버튼' 클릭 시 호출되는 함수입니다.

    [구현해야 할 내용]
    1. Firebase Firestore(또는 백엔드 저장소)의 해당 검사 문서에 판독문 저장/업데이트
    2. 저장 성공/실패 피드백 메시지 출력
    """
    pass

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
                    # handle_select_tool(tool_name=tool_key)

    # 중앙: 영상 표시 화면
    with viewer_col:
        with st.container(border=True, height=560):
            st.markdown(
                "<div style='height: 100%; display: flex; align-items: center; justify-content: center; font-size: 1.3rem; font-weight: 600;'>영상 표시 화면</div>",
                unsafe_allow_html=True,
            )
            st.image("images/sample_image.jpg", caption="샘플 이미지", width=400) 
            # render_image_viewer_canvas(active_tool=st.session_state.get("active_tool"))

    # 우측: 상단 환자 정보 표시 영역 / 하단 판독문 표시/작성 영역 + 저장 버튼
    with info_col:
        with st.container(border=True):
            st.markdown('<div class="detail-heading">환자 정보 표시 영역</div>', unsafe_allow_html=True)
            # render_patient_info_panel()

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
                # handle_save_report(report_text=report_text)