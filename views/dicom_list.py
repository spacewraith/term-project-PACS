from datetime import date

import streamlit as st
import pandas as pd
import numpy as np

TABLE_COLUMNS = ["환자id", "환자 이름", "성별/나이", "검사일", "모달리티", "촬영 방향", "상태"]
STATUS_LABELS = {"registered": "판독 대기", "in_review": "판독 중", "reviewed": "판독 완료"}
ALL = "전체"

# ==========================================
# 동작 함수 (구현필요)
# ==========================================

def load_dicom_records(filters: dict | None = None) -> pd.DataFrame:
    """DICOM 검사 목록을 조회해 DataFrame으로 반환하는 함수입니다.

    [구현해야 할 내용]
    1. 로그인한 사용자(st.session_state["user"])의 역할에 맞게 Firestore studies 조회
       - 등록 담당자(registrar): registered_by == 내 uid
       - 검토 담당자(reviewer) : reviewer == 내 uid
       - 관리 담당자(admin)    : 전체
       예) db.collection("studies").where(filter=FieldFilter("reviewer", "==", uid)).stream()
    2. filters가 있으면 조건에 맞게 필터링 (pandas로 처리하면 간단함)
       - patient_name : 이름에 포함되는지 (부분 일치)
       - start_date / end_date : 검사일 범위
       - modality, view_position, status : 값이 같은지
    3. 검사일 최신순 정렬
    4. 아래 컬럼을 가진 DataFrame 반환
       환자id, 환자 이름, 성별/나이("M / 46세"), 검사일("2026-11-02"), 모달리티, 촬영 방향,
       상태(판독 대기/판독 중/판독 완료), study_id(상세 화면 이동용, 표에는 안 보임)
    """
    # TODO: 위 내용을 구현한 뒤 아래 샘플 데이터를 지우세요.
    return pd.DataFrame(
        [
            {"환자id": "PT-0005", "환자 이름": "CHOI WOOJIN", "성별/나이": "M / 68세", "검사일": "2026-11-27",
             "모달리티": "DX", "촬영 방향": "PA", "상태": "판독 대기", "study_id": "STD-105"},
            {"환자id": "PT-0003", "환자 이름": "LEE JUNHO", "성별/나이": "M / 59세", "검사일": "2026-11-15",
             "모달리티": "DX", "촬영 방향": "AP", "상태": "판독 중", "study_id": "STD-103"},
            {"환자id": "PT-0001", "환자 이름": "HONG GILDONG", "성별/나이": "M / 46세", "검사일": "2026-11-02",
             "모달리티": "DX", "촬영 방향": "PA", "상태": "판독 완료", "study_id": "STD-101"},
        ]
    )


def handle_apply_filter(
    patient_name: str,
    start_date,
    end_date,
    modality: str,
    view_position: str,
    status: str,
) -> None:
    """필터 모달의 '결정' 버튼 클릭 시 호출되는 함수입니다.

    [구현해야 할 내용]
    1. 전달받은 필터 조건을 dictionary로 st.session_state["filter_conditions"]에 저장
       ("전체"로 선택된 항목은 None으로 저장)
       예) {"patient_name": "hong", "start_date": date(...), "end_date": date(...),
            "modality": "DX", "view_position": None, "status": "registered"}
    2. st.rerun() 호출 → 리스트 갱신 (dialog는 rerun 되면 자동으로 닫힘)
    """
    # TODO: 위 내용을 구현한 뒤 아래 줄을 지우세요.
    st.write(
        f"결정 버튼 클릭: 이름={patient_name}, 기간={start_date}~{end_date}, "
        f"모달리티={modality}, 촬영 방향={view_position}, 상태={status}"
    )


def handle_reset_filter() -> None:
    """필터 모달의 '초기화' 버튼 클릭 시 호출되는 함수입니다.

    [구현해야 할 내용]
    1. st.session_state["filter_conditions"] = {} 로 초기화
    2. st.rerun() 호출
    """
    # TODO: 위 내용을 구현한 뒤 아래 줄을 지우세요.
    st.write("초기화 버튼 클릭")


def load_preview_image(study_id: str):
    """미리보기 영역에 띄울 섬네일 이미지를 반환하는 함수입니다.

    [구현해야 할 내용]
    1. Firestore studies/{study_id} 문서에서 dcm_path 조회
    2. dcm_path의 DICOM 파일을 pydicom으로 읽기 (예: data/dicom/xxx.dcm)
    3. 픽셀 배열을 Window Center/Width로 0~255 uint8 이미지로 변환
       (MONOCHROME1이면 밝기 반전)
    4. OpenCV(cv2.resize)로 작게 줄여 numpy 배열 반환
       (@st.cache_data를 붙이면 같은 영상을 다시 읽지 않아 빨라짐)
    """
    # TODO: 위 내용을 구현한 뒤 아래 샘플 이미지를 지우세요.
    return _make_sample_xray()


def load_study_info(study_id: str) -> dict:
    """정보 표시 영역에 보여줄 검사 정보를 반환하는 함수입니다.

    [구현해야 할 내용]
    1. Firestore studies/{study_id} 문서 조회
    2. registered_by, reviewer(uid)는 users 컬렉션에서 이름(display_name)으로 바꿔서 반환
    3. 반환 형태
       {"patient_name", "patient_id", "patient_sex", "patient_age", "study_date",
        "modality", "view_position", "registered_by", "reviewer", "status", "report"}
    """
    # TODO: 위 내용을 구현한 뒤 아래 샘플 데이터를 지우세요.
    return {
        "patient_name": "HONG GILDONG",
        "patient_id": "PT-0001",
        "patient_sex": "M",
        "patient_age": 46,
        "study_date": "2026-11-02",
        "modality": "DX",
        "view_position": "PA",
        "registered_by": "이등록",
        "reviewer": "박판독",
        "status": "reviewed",
        "report": "우상엽에 약 1.5cm 결절 의심. 추적 CT 권고. (예시 데이터)",
    }


def handle_open_detail(study_id: str) -> None:
    """'상세 보기' 버튼 클릭 시 호출되는 함수입니다.

    [구현해야 할 내용]
    1. st.session_state["selected_study"] = study_id 저장
    2. st.session_state["page"] = "detail" 로 변경 후 st.rerun() 호출
    """
    # TODO: 위 내용을 구현한 뒤 아래 줄을 지우세요.
    st.write(f"상세 보기 버튼 클릭: study_id={study_id}")


def _make_sample_xray(size: int = 400) -> np.ndarray:
    """(샘플 데이터용) 흉부 X-ray처럼 보이는 흑백 이미지. 구현이 끝나면 지워도 됩니다."""
    y, x = np.mgrid[0:size, 0:size] / size
    img = 0.75 - 0.15 * np.abs(x - 0.5)
    for cx in (0.32, 0.68):  # 폐
        img -= 0.45 * np.exp(-(((x - cx) / 0.14) ** 2 + ((y - 0.5) / 0.3) ** 2) * 2)
    img += 0.3 * np.exp(-(((x - 0.54) / 0.11) ** 2 + ((y - 0.63) / 0.11) ** 2) * 2)  # 심장
    img += 0.25 * np.exp(-(((x - 0.33) / 0.025) ** 2 + ((y - 0.38) / 0.025) ** 2))  # 결절
    return (np.clip(img, 0, 1) * 255).astype(np.uint8)

# ==========================================
# UI 외형 렌더링
# ==========================================

@st.dialog("리스트 필터")
def _filter_modal_ui() -> None:
    patient_name = st.text_input("환자 이름", placeholder="환자 이름 (일부만 입력 가능)")

    use_date = st.checkbox("검사일 기간으로 찾기")
    start_date = end_date = None
    if use_date:
        d_start_col, d_tilde_col, d_end_col = st.columns([2.2, 0.3, 2.2], vertical_alignment="center")
        with d_start_col:
            start_date = st.date_input(
                "검사일 시작", value=date.today().replace(day=1), label_visibility="collapsed"
            )
        with d_tilde_col:
            st.markdown("<div style='text-align:center; font-weight:700;'>~</div>", unsafe_allow_html=True)
        with d_end_col:
            end_date = st.date_input("검사일 종료", value=date.today(), label_visibility="collapsed")

    mod_col, view_col, status_col = st.columns(3)
    with mod_col:
        modality = st.selectbox("모달리티", options=[ALL, "CR", "DX"])
    with view_col:
        view_position = st.selectbox("촬영 방향", options=[ALL, "PA", "AP", "LATERAL"])
    with status_col:
        status = st.selectbox(
            "상태", options=[ALL] + list(STATUS_LABELS.keys()),
            format_func=lambda k: STATUS_LABELS.get(k, k),
        )

    if start_date and end_date and start_date > end_date:
        st.warning("시작 날짜가 종료 날짜보다 늦습니다.")

    b1, b2 = st.columns(2)
    with b1:
        reset_clicked = st.button("초기화", use_container_width=True, key="btn_filter_reset")
    with b2:
        confirm_clicked = st.button("결정", type="primary", use_container_width=True, key="btn_filter_confirm")
    if reset_clicked:
        handle_reset_filter()
    if confirm_clicked:
        handle_apply_filter(
            patient_name=patient_name,
            start_date=start_date,
            end_date=end_date,
            modality=modality,
            view_position=view_position,
            status=status,
        )


def render_dicom_list_ui() -> None:
    st.markdown('<div class="list-page-title">영상 리스트</div>', unsafe_allow_html=True)

    df = load_dicom_records(st.session_state.get("filter_conditions"))
    if df is None:
        df = pd.DataFrame(columns=TABLE_COLUMNS + ["study_id"])

    left_col, right_col = st.columns([1.25, 1], gap="large")
    selected_row = None

    # 좌측: 필터 및 검색 버튼 + dicom 리스트 표 영역
    with left_col:
        with st.container(border=True):
            if st.button("🔎 필터 및 검색", use_container_width=True, key="btn_open_filter_modal"):
                _filter_modal_ui()

            filters = st.session_state.get("filter_conditions")
            st.caption(f"적용된 필터: {filters}" if filters else "필터 없음")
            st.markdown(f'<div class="box-heading">검사 목록 ({len(df)}건)</div>', unsafe_allow_html=True)

            if not df.empty:
                event = st.dataframe(
                    df[TABLE_COLUMNS],
                    use_container_width=True,
                    hide_index=True,
                    on_select="rerun",
                    selection_mode="single-row",
                    key="study_table",
                )
                rows = event.selection.rows if event and event.selection else []
                if rows and rows[0] < len(df):
                    selected_row = df.iloc[rows[0]].to_dict()
            else:
                st.dataframe(pd.DataFrame(columns=TABLE_COLUMNS), use_container_width=True, hide_index=True)
                st.caption("표시할 검사가 없습니다.")

    # 우측: 상단 미리보기 영역 / 하단 정보 표시 영역
    with right_col:
        with st.container(border=True):
            st.markdown('<div class="box-heading">미리보기</div>', unsafe_allow_html=True)
            if selected_row is None:
                st.info("목록에서 검사를 선택하세요.")
            else:
                image = load_preview_image(selected_row["study_id"])
                if image is not None:
                    st.image(image, use_container_width=True)

        with st.container(border=True):
            st.markdown('<div class="box-heading">정보</div>', unsafe_allow_html=True)
            if selected_row is None:
                st.info("검사를 선택하면 환자 정보와 판독문이 표시됩니다.")
                return

            info = load_study_info(selected_row["study_id"]) or {}
            c1, c2 = st.columns(2)
            with c1:
                st.markdown(f"**환자** {info.get('patient_name', '-')} ({info.get('patient_id', '-')})")
                st.markdown(f"**성별/나이** {info.get('patient_sex', '-')} / {info.get('patient_age', '-')}세")
                st.markdown(f"**검사일** {info.get('study_date', '-')}")
            with c2:
                st.markdown(f"**모달리티** {info.get('modality', '-')} · {info.get('view_position', '-')}")
                st.markdown(f"**등록** {info.get('registered_by', '-')} · **검토** {info.get('reviewer', '-')}")
                st.markdown(f"**상태** {STATUS_LABELS.get(info.get('status'), info.get('status', '-'))}")

            st.markdown("**판독 소견**")
            if info.get("report"):
                st.info(info["report"])
            else:
                st.caption("아직 작성된 판독문이 없습니다.")

            if st.button("상세 보기", type="primary", use_container_width=True, key="btn_open_detail"):
                handle_open_detail(selected_row["study_id"])