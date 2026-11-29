import streamlit as st
import pandas as pd

def load_dicom_records(filters: dict | None = None) -> pd.DataFrame:
    """DICOM 검사 목록 데이터를 조회해 DataFrame으로 반환하는 함수입니다.

    [구현해야 할 내용]
    1. filters(환자 이름, 시작/종료 날짜, 부위, 모달리티 등)가 있으면 조건에 맞게 필터링
    2. Firestore(또는 로컬/스토리지 메타데이터)에서 검사 목록 조회
    3. '환자 id', '환자 이름', '성별/나이', '검사일', '부위', '모달리티' 등
       표 컬럼과 상세 조회용 식별자(study_id 또는 dcm_path)를 포함한 DataFrame 반환
    """
    pass


def handle_apply_filter(
    patient_name: str,
    start_date,
    end_date,
    body_part: str,
    modality: str,
) -> None:
    """필터 모달의 '결정 버튼' 클릭 시 호출되는 함수입니다.

    [구현해야 할 내용]
    1. 전달받은 필터 조건들을 dictionary 형태로 st.session_state["filter_conditions"]에 저장
    2. st.session_state["filter_modal_open"] = False 처리
    3. st.rerun() 호출하여 필터링된 리스트 갱신
    """
    pass


def render_preview_thumbnail(selected_row: dict | None) -> None:
    """우측 상단 '미리보기 영역(영상 섬네일 표시)'에 이미지를 띄우는 함수입니다.

    [구현해야 할 내용]
    1. selected_row가 없으면 안내 문구 표시
    2. 선택된 항목의 DICOM 파일을 불러와(pydicom) 대표/중간 슬라이스 추출
    3. OpenCV(cv2) / NumPy로 8-bit 이미지 변환 후 st.image()로 섬네일 출력
    """
    pass


def render_record_info_and_report(selected_row: dict | None) -> None:
    """우측 하단 '정보 표시 영역(환자 정보, 판독문 등 표시)'을 구성하는 함수입니다.

    [구현해야 할 내용]
    1. selected_row가 없으면 안내 문구 표시
    2. 환자 기본 정보 및 저장된 판독문 내용을 화면에 표시
    3. '상세 보기' 버튼을 두어 클릭 시 st.session_state["selected_study"] 저장 후
       상세 페이지("detail")로 이동하는 로직 연결
    """
    pass

# ==========================================
# UI 외형 렌더링
# ==========================================

@st.dialog("리스트 필터")
def _filter_modal_ui() -> None:
    patient_name = st.text_input(
        "환자 이름 입력 칸",
        placeholder="환자 이름 입력 칸",
        label_visibility="collapsed",
    )

    d_start_col, d_tilde_col, d_end_col = st.columns([2.2, 0.3, 2.2], vertical_alignment="center")
    with d_start_col:
        start_date = st.date_input("진료 날짜 기간 시작", label_visibility="collapsed")
    with d_tilde_col:
        st.markdown("<div style='text-align:center; font-weight:700;'>~</div>", unsafe_allow_html=True)
    with d_end_col:
        end_date = st.date_input("진료 날짜 기간 종료", label_visibility="collapsed")

    part_col, mod_col = st.columns(2)
    with part_col:
        body_part = st.selectbox(
            "부위 선택 칸",
            options=["부위 선택 칸", "두부(Head)", "흉부(Chest)", "복부(Abdomen)", "척추(Spine)", "사지(Extremity)"],
            label_visibility="collapsed",
        )
    with mod_col:
        modality = st.selectbox(
            "모달 종류 선택 칸",
            options=["모달 종류 선택 칸", "CT", "MRI", "X-RAY", "US"],
            label_visibility="collapsed",
        )

    st.markdown("<div style='text-align:center; line-height:1.2; margin: 0.8rem 0;'>.<br>.<br>.</div>", unsafe_allow_html=True)

    if st.button("결정 버튼", use_container_width=True, key="btn_filter_confirm"):
        # handle_apply_filter(
        #    patient_name=patient_name,
        #    start_date=start_date,
        #    end_date=end_date,
        #    body_part=body_part,
        #    modality=modality,
        #)

        st.write("결정 버튼 클릭")

def render_dicom_list_ui() -> None:
    st.markdown('<div class="list-page-title">영상 리스트 영역</div>', unsafe_allow_html=True)

    left_col, right_col = st.columns([1.25, 1], gap="large")

    # 좌측: 필터 및 검색 버튼 + dicom 리스트 표 영역
    with left_col:
        with st.container(border=True):
            if st.button("필터 및 검색 버튼", use_container_width=True, key="btn_open_filter_modal"):
                _filter_modal_ui()

            st.markdown("<div style='height: 0.6rem;'></div>", unsafe_allow_html=True)
            st.markdown('<div class="box-heading">dicom 리스트 영역</div>', unsafe_allow_html=True)

            # df = load_dicom_records(st.session_state.get("filter_conditions"))
            # selected_row = None

            sample_records = [
                {
                    "환자id": "PT-0001",
                    "환자 이름": "남재희",
                    "성별/나이": "M / 24세",
                    "검사일": "2026-11-28",
                    "부위": "흉부 (Chest)",
                    "모달리티": "CT",
                    "판독 소견": "특이 이상 소견 없음 (예시 데이터)",
                }
            ]
            df = pd.DataFrame(sample_records)
            selected_row = sample_records[0]

            if df is not None and not df.empty:
                event = st.dataframe(
                    df[["환자id", "환자 이름", "성별/나이", "검사일", "부위", "모달리티"]],
                    use_container_width=True,
                    hide_index=True,
                    on_select="rerun",
                    selection_mode="single-row",
                )
                selected_indices = event.selection.rows if event and event.selection else []
                if selected_indices:
                    selected_row = df.iloc[selected_indices[0]].to_dict()
            else:
                st.dataframe(
                    pd.DataFrame(columns=["환자id", "환자 이름", "성별/나이", "검사일", "부위", "모달리티"]),
                    use_container_width=True,
                    hide_index=True,
                )

    # 우측: 상단 미리보기 영역 / 하단 정보 표시 영역
    with right_col:
        with st.container(border=True):
            st.markdown('<div class="box-heading">미리보기 영역</div>', unsafe_allow_html=True)
            st.image("images/sample_image.jpg", caption="샘플 이미지", width=400) 
            # render_preview_thumbnail(selected_row=selected_row)

        st.markdown("<div style='height: 0.8rem;'></div>", unsafe_allow_html=True)

        with st.container(border=True):
            st.markdown('<div class="box-heading">정보 표시 영역</div>', unsafe_allow_html=True)
            # render_record_info_and_report(selected_row=selected_row)