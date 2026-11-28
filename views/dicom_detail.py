import streamlit as st

# ==========================================
# UI 외형 렌더링
# ==========================================

def render_dicom_detail_ui() -> None:
    st.markdown('<div class="detail-page-title">영상 상세 페이지</div>', unsafe_allow_html=True)
