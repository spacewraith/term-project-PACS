import pandas as pd
import streamlit as st

def render_dicom_upload_ui() -> None:
    st.markdown('<div class="list-page-title">DICOM 등록</div>', unsafe_allow_html=True)

    # reviewers = load_reviewer_candidates() or []
    reviewers = []
    if not reviewers:
        st.warning("검토 담당자 계정이 없습니다. 관리 담당자에게 검토 담당자 지정을 요청하세요.")

    left, right = st.columns([1, 1.4], gap="large")
    with left:
        with st.container(border=True):
            files = st.file_uploader(
                "DICOM 파일 (.dcm, 여러 개 선택 가)", accept_multiple_files=True, key="dicom_uploader"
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

    # parsed_result = parse_uploaded_files(files or [])
    parsed_result = ([], [])
    parsed, errors = parsed_result if parsed_result else ([], [])

    with right:
        with st.container(border=True):
            st.markdown('<div class="box-heading">메타데이터 미리보기</div>', unsafe_allow_html=True)

            for msg in errors:
                st.error(msg)

            if parsed:
                st.dataframe(pd.DataFrame(parsed), use_container_width=True, hide_index=True)
            else:
                st.dataframe(
                    pd.DataFrame(
                        columns=[
                            "파일",
                            "환자id",
                            "환자 이름",
                            "성별/나이",
                            "검사일",
                            "모달리티",
                            "촬영 방향",
                            "픽셀 간격(mm)",
                        ]
                    ),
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
        # handle_register(parsed=parsed, reviewer_uid=reviewer_uid)
        st.write("등록 버튼 클릭")