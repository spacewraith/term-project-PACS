import pandas as pd
import streamlit as st

PREVIEW_COLUMNS = ["파일", "환자id", "환자 이름", "성별/나이", "검사일", "모달리티", "촬영 방향", "픽셀 간격(mm)"]

# ==========================================
# 동작 함수 스켈레톤
# ==========================================

def load_reviewer_candidates() -> list[dict]:
    """검토 담당자 목록을 조회해 반환하는 함수입니다.

    [구현해야 할 내용]
    1. Firestore users 컬렉션에서 role이 'reviewer'인 사용자 목록 조회
    2. [{"uid": "...", "name": "...", "email": "..."}, ...] 형태의 리스트 반환
       (name은 users 문서의 display_name)
    """
    # TODO: 위 내용을 구현한 뒤 아래 샘플 데이터를 지우세요.
    return [
        {"uid": "u_rev_1", "name": "박판독", "email": "rev1@pacs.local"},
        {"uid": "u_rev_2", "name": "최검토", "email": "rev2@pacs.local"},
    ]

def parse_uploaded_files(files) -> tuple[list[dict], list[str]]:
    """업로드한 DICOM 파일들을 파싱해 (성공 목록, 오류 메시지 목록)을 반환하는 함수입니다.

    [구현해야 할 내용]
    1. 각 파일의 바이트 데이터(f.getvalue())를 pydicom으로 읽기
       pydicom.dcmread(io.BytesIO(data), force=True)
    2. 'PixelData' 존재 여부 등 유효한 DICOM 영상인지 검증 → 실패하면 오류 목록에 "파일명: 이유" 추가
    3. 환자/검사 메타데이터 추출
       - 환자id(PatientID), 환자 이름(PatientName, "HONG^GILDONG" → "HONG GILDONG")
       - 성별(PatientSex), 나이(PatientAge, "046Y" → 46)
       - 검사일(StudyDate, "20261102" → datetime), 모달리티(Modality), 촬영 방향(ViewPosition)
       - 픽셀 간격(PixelSpacing, 없으면 ImagerPixelSpacing) → [세로, 가로]
    4. 성공 목록 항목 형태
       - 화면 미리보기용: PREVIEW_COLUMNS 의 키 ("파일", "환자id", ...)
       - 등록용: "_data"(파일 bytes), "_meta"(studies 문서에 넣을 dict)
         ("_"로 시작하는 키는 미리보기 표에 표시되지 않음)
    """
    # TODO: 위 내용을 구현한 뒤 아래 샘플 데이터를 지우세요.
    parsed = [
        {
            "파일": f.name,
            "환자id": f"PT-000{i + 1}",
            "환자 이름": "HONG GILDONG (예시)",
            "성별/나이": "M / 46세",
            "검사일": "2026-11-02",
            "모달리티": "DX",
            "촬영 방향": "PA",
            "픽셀 간격(mm)": "[0.35, 0.35]",
        }
        for i, f in enumerate(files)
    ]
    return parsed, []

def handle_register(parsed: list[dict] | None, reviewer_uid: str | None) -> None:
    """선택한 검토 담당자에게 배정하여 DICOM 검사를 등록하는 함수입니다.

    [구현해야 할 내용]
    1. 현재 로그인한 사용자 정보(등록자 uid) 및 parsed, reviewer_uid 유효성 확인
    2. 각 항목의 DICOM 파일(_data)을 저장하고 경로(dcm_path) 확보
       예) data/dicom/파일이름.dcm 에 저장 → dcm_path = "dicom/파일이름.dcm"
    3. Firestore studies 컬렉션에 문서 생성
       {**_meta, "dcm_path": ..., "registered_by": 내 uid, "reviewer": reviewer_uid,
        "status": "registered", "report": ""}
    4. 진행률(st.progress) 표시 및 성공/실패 결과 메시지 출력
    """
    # TODO: 위 내용을 구현한 뒤 아래 줄을 지우세요.
    st.write(f"등록 버튼 클릭: 파일 {len(parsed or [])}개, reviewer_uid={reviewer_uid}")


# ==========================================
# UI 외형 렌더링
# ==========================================

def render_dicom_upload_ui() -> None:
    st.markdown('<div class="list-page-title">DICOM 등록</div>', unsafe_allow_html=True)

    reviewers = load_reviewer_candidates() or []
    if not reviewers:
        st.warning("검토 담당자 계정이 없습니다. 관리 담당자에게 검토 담당자 지정을 요청하세요.")

    left, right = st.columns([1, 1.4], gap="large")

    # 좌측: 파일 업로드 + 검토 담당자 배정
    with left:
        with st.container(border=True):
            files = st.file_uploader(
                "DICOM 파일 (.dcm, 여러 개 선택 가능)",
                accept_multiple_files=True, 
                key="dicom_uploader"
            )

            reviewer_uid = None
            if reviewers:
                reviewer_map = {
                    r["uid"]: f"{r.get('name', r['uid'])} ({r.get('email', '')})".strip()
                    for r in reviewers
                }
                reviewer_uid = st.selectbox(
                    "검토 담당자 배정",
                    options=list(reviewer_map.keys()),
                    format_func=lambda uid: reviewer_map[uid],
                )

    parsed_result = parse_uploaded_files(files or [])
    parsed, errors = parsed_result if parsed_result else ([], [])

    with right:
        with st.container(border=True):
            st.markdown('<div class="box-heading">메타데이터 미리보기</div>', unsafe_allow_html=True)

            for msg in errors:
                st.error(msg)

            if parsed:
                st.dataframe(
                    pd.DataFrame(parsed).reindex(columns=PREVIEW_COLUMNS), 
                    use_container_width=True, 
                    hide_index=True)
            else:
                st.dataframe(
                    pd.DataFrame(columns=PREVIEW_COLUMNS),
                    use_container_width=True,
                    hide_index=True,
                )
                st.caption("파일을 올리면 여기에 DICOM 정보가 표시됩니다.")

    st.markdown("<div style='height: 0.6rem;'></div>", unsafe_allow_html=True)

    if st.button(
        "등록",
        type="primary",
        disabled=not (parsed and reviewer_uid),
        key="btn_register",
    ):
        handle_register(parsed=parsed, reviewer_uid=reviewer_uid)