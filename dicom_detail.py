"""Team C: original-pixel annotation editor and revision history."""
import uuid
import numpy as np
import pydicom
import streamlit as st
from PIL import Image, ImageDraw
from firebase_admin import firestore
from dicom_upload import ROOT


def window_image(ds, center, width):
    a = ds.pixel_array.astype(np.float64)
    a = a * float(ds.get('RescaleSlope', 1)) + float(ds.get('RescaleIntercept', 0))
    if width < 1:
        raise ValueError('Invalid width')
    if width == 1:
        a = np.where(a > center - .5, 255, 0)
    else:
        a = np.clip((a - (center - .5)) / (width - 1) + .5, 0, 1) * 255
    if ds.PhotometricInterpretation == 'MONOCHROME1':
        a = 255 - a
    return Image.fromarray(np.rint(a).astype(np.uint8)).convert('RGB')


def validate_box(box, w, h):
    x1, y1, x2, y2 = [float(box[k]) for k in ('x_min', 'y_min', 'x_max', 'y_max')]
    if not (0 <= x1 < x2 <= w and 0 <= y1 < y2 <= h):
        raise ValueError('Invalid box coordinates')
    return dict(box, x_min=x1, y_min=y1, x_max=x2, y_max=y2)


def save_revision(db, ref, uid, boxes, expected, prediction_id, w, h, status):
    @firestore.transactional
    def commit(tx):
        doc = ref.get(transaction=tx).to_dict()
        if not doc or doc['uploaded_by'] != uid:
            raise PermissionError()
        if doc['current_revision'] != expected or doc.get('active_prediction_id') != prediction_id:
            raise ValueError('Conflict')
        rev = expected + 1
        payload = dict(revision=rev, boxes=boxes, prediction_id=prediction_id,
                       coordinate_space='original_pixel', image_width=w, image_height=h,
                       updated_by=uid, updated_at=firestore.SERVER_TIMESTAMP, review_status=status)
        tx.create(ref.collection('revisions').document(str(rev)), payload)
        tx.set(ref.collection('annotations').document('current'), payload)
        tx.update(ref, dict(current_revision=rev, review_status=status, updated_at=firestore.SERVER_TIMESTAMP))
    commit(db.transaction())


def render_detail_page(db, user_uid, dicom_id):
    st.header('DICOM 영상 뷰어')
    if not user_uid or not dicom_id:
        st.error('로그인 및 영상 선택이 필요합니다.'); return
    try:
        ref = db.collection('dicoms').document(dicom_id)
        doc = ref.get().to_dict()
        if not doc or doc['uploaded_by'] != user_uid:
            st.error('접근 권한이 없습니다.'); return
        path = (ROOT / doc['storage_path']).resolve()
        if path.parent != ROOT:
            raise ValueError('Invalid storage path')
        ds = pydicom.dcmread(path)
        w, h = int(ds.Columns), int(ds.Rows)
        pid = doc.get('active_prediction_id')
        pred = ref.collection('predictions').document(pid).get().to_dict() if pid else None
        if pid and (not pred or pred.get('coordinate_space') != 'original_pixel' or (pred.get('image_width'), pred.get('image_height')) != (w,h)):
            raise ValueError('Invalid prediction contract')
        ai = [validate_box(b,w,h) for b in (pred or {}).get('boxes', [])]
        current = ref.collection('annotations').document('current').get().to_dict() or {}
        key = f'editor:{user_uid}:{dicom_id}:{doc["current_revision"]}:{pid}'
        if key not in st.session_state:
            st.session_state[key] = [validate_box(b,w,h) for b in current.get('boxes', [])]
        boxes = st.session_state[key]
        raw = ds.pixel_array.astype(float) * float(ds.get('RescaleSlope',1)) + float(ds.get('RescaleIntercept',0))
        md = doc['metadata']
        center = st.number_input('Window Center', value=float(md['window_center'] if md.get('window_center') is not None else (raw.min()+raw.max())/2), key=key+'wc')
        width = st.number_input('Window Width', min_value=1., value=max(1.,float(md['window_width'] if md.get('window_width') is not None else raw.max()-raw.min())), key=key+'ww')
        zoom = st.slider('확대', .25, 2., .75, .25, key=key+'zoom')
        show_ai = st.checkbox('AI 결과 표시', True)
        if ai and st.button('AI 박스 복사'):
            boxes.extend(dict(b, box_id=uuid.uuid4().hex, parent_box_id=b['box_id'], source='user', prediction_id=pid) for b in ai)
            for b in boxes: b.pop('confidence', None)
        if st.button('박스 추가'):
            boxes.append(dict(box_id=uuid.uuid4().hex, parent_box_id=None, source='user', label='pneumonia', x_min=0.,y_min=0.,x_max=float(w)/4,y_max=float(h)/4))
        # Numeric editor deliberately keeps all coordinates in original image space.
        if boxes:
            selected = st.selectbox('편집할 박스', [b['box_id'] for b in boxes], key=key+'selection')
            b = next(b for b in boxes if b['box_id']==selected)
            with st.form(key+selected):
                coords = {k: st.number_input(k, value=float(b[k]), min_value=0., max_value=float(w if k.startswith('x') else h)) for k in ('x_min','y_min','x_max','y_max')}
                if st.form_submit_button('박스 수정'):
                    try: b.update(validate_box(dict(b, **coords),w,h))
                    except ValueError: st.warning('좌표 범위를 확인하세요.')
            if st.button('선택 박스 삭제'):
                boxes.remove(b); st.rerun()
        image = window_image(ds,center,width)
        draw = ImageDraw.Draw(image)
        for group,color in [(ai if show_ai else [],'cyan'),(boxes,'lime')]:
            for b in group:
                draw.rectangle([b['x_min'],b['y_min'],b['x_max'],b['y_max']],outline=color,width=max(1,w//300))
                if color=='cyan': draw.text((b['x_min'],b['y_min']),f"AI {b.get('confidence',0):.2f}",fill=color)
        st.image(image.resize((max(1,round(w*zoom)),max(1,round(h*zoom)))), width=max(1,round(w*zoom)))
        st.caption('파란색: AI / 초록색: 사용자 · 교육용')
        status = st.selectbox('검토 상태', ['in_review','reviewed'])
        if st.button('검토 저장'):
            save_revision(db,ref,user_uid,[validate_box(b,w,h) for b in boxes],doc['current_revision'],pid,w,h,status)
            st.session_state.pop(key,None); st.rerun()
        with st.expander('검토 이력'):
            for rev in ref.collection('revisions').order_by('revision',direction=firestore.Query.DESCENDING).stream():
                st.json(rev.to_dict())
    except Exception:
        st.error('뷰어 오류 또는 저장 충돌. 페이지를 다시 열고 관리자에게 문의하세요.')
