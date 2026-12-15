"""Team C: owner-scoped DICOM list."""
import streamlit as st
from google.cloud.firestore_v1.base_query import FieldFilter


def render_list_page(db, user_uid):
    st.header('DICOM 영상 목록')
    if not user_uid:
        st.error('로그인이 필요합니다.'); return None
    search = st.text_input('영상 ID 검색').strip().lower()
    detection = st.selectbox('AI 상태', ['all', 'pending', 'processing', 'completed', 'failed'])
    review = st.selectbox('검토 상태', ['all', 'unreviewed', 'in_review', 'reviewed'])
    try:
        docs = db.collection('dicoms').where(filter=FieldFilter('uploaded_by', '==', user_uid)).stream()
        rows = [d.to_dict() for d in docs]
        rows = [r for r in rows if search in r['dicom_id'].lower() and
                (detection == 'all' or r['detection_status'] == detection) and
                (review == 'all' or r['review_status'] == review)]
        rows.sort(key=lambda r: str(r.get('uploaded_at', '')), reverse=True)
        st.caption(f'총 {len(rows)}건')
        if not rows:
            st.info('검색 결과가 없습니다.'); return None
        st.dataframe([{'영상 ID': r['dicom_id'], 'AI 상태': r['detection_status'],
                       '검토 상태': r['review_status'], '업로드': str(r.get('uploaded_at', ''))} for r in rows], hide_index=True)
        selected = st.selectbox('영상 선택', [r['dicom_id'] for r in rows])
        if st.button('뷰어 열기'):
            st.session_state['selected_dicom_id'] = selected
            return selected
    except Exception:
        st.error('영상 목록을 불러올 수 없습니다.')
    return None
