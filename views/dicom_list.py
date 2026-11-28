import streamlit as st
import pandas as pd

# ==========================================
# UI 외형 렌더링
# ==========================================

def render_dicom_list_ui() -> None:
    st.markdown('<div class="list-page-title">영상 리스트 영역</div>', unsafe_allow_html=True)

    left_col, right_col = st.columns([1.25, 1], gap="large")

    # 좌측: 필터 및 검색 버튼 + dicom 리스트 표 영역
    with left_col:
        with st.container(border=True):
            if st.button("필터 및 검색 버튼", use_container_width=True, key="btn_open_filter_modal"):
                st.write("필터 버튼 클릭")

            st.markdown("<div style='height: 0.6rem;'></div>", unsafe_allow_html=True)
            st.markdown('<div class="box-heading">dicom 리스트 영역</div>', unsafe_allow_html=True)

            #df = None
            #selected_row = None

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
            #render_preview_thumbnail(selected_row=selected_row)

        st.markdown("<div style='height: 0.8rem;'></div>", unsafe_allow_html=True)

        with st.container(border=True):
            st.markdown('<div class="box-heading">정보 표시 영역</div>', unsafe_allow_html=True)
            #render_record_info_and_report(selected_row=selected_row)