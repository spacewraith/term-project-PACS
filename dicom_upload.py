"""Team C: upload of educational, de-identified chest radiographs."""
import io
import os
import uuid
from pathlib import Path

import numpy as np
import pydicom
import streamlit as st
from pydicom.dataset import FileDataset, FileMetaDataset
from pydicom.uid import ExplicitVRLittleEndian, generate_uid
from firebase_admin import firestore

ROOT = Path(os.environ.get('DICOM_STORAGE_DIR', 'storage/dicom')).resolve()
MAX_BYTES = 32 * 1024 * 1024


def validate_dicom(name, data):
    if not name.lower().endswith('.dcm') or not 0 < len(data) <= MAX_BYTES:
        raise ValueError('DCM 파일만 허용됩니다 (최대 32 MB).')
    ds = pydicom.dcmread(io.BytesIO(data), force=False)
    if str(ds.get('Modality', '')) not in ('CR', 'DX'):
        raise ValueError('CR/DX 영상만 지원합니다.')
    if int(ds.get('NumberOfFrames', 1)) != 1 or int(ds.get('SamplesPerPixel', 1)) != 1:
        raise ValueError('단일 프레임 흑백 영상만 지원합니다.')
    if ds.get('PhotometricInterpretation') not in ('MONOCHROME1', 'MONOCHROME2'):
        raise ValueError('지원하지 않는 영상 형식입니다.')
    if not 0 < int(ds.Rows) * int(ds.Columns) <= 4096**2:
        raise ValueError('영상 크기 제한을 초과했습니다.')
    if str(ds.get('BurnedInAnnotation', '')).upper() == 'YES':
        raise ValueError('개인정보가 영상에 포함될 수 있습니다.')
    pixels = ds.pixel_array
    if pixels.shape != (int(ds.Rows), int(ds.Columns)) or pixels.dtype.kind not in 'iu':
        raise ValueError('픽셀 데이터가 올바르지 않습니다.')
    return ds, pixels


def anonymize_dicom(ds, pixels, case_id):
    # Rebuild from an allowlist rather than copying patient/private tags.
    meta = FileMetaDataset()
    meta.TransferSyntaxUID = ExplicitVRLittleEndian
    meta.MediaStorageSOPClassUID = ds.SOPClassUID
    meta.MediaStorageSOPInstanceUID = generate_uid()
    out = FileDataset(None, {}, file_meta=meta, preamble=b'\0' * 128)
    for key in ('SOPClassUID', 'Modality', 'Rows', 'Columns', 'SamplesPerPixel',
                'PhotometricInterpretation', 'BitsAllocated', 'BitsStored', 'HighBit',
                'PixelRepresentation', 'RescaleSlope', 'RescaleIntercept',
                'WindowCenter', 'WindowWidth', 'VOILUTFunction'):
        if key in ds:
            out.add(ds.data_element(key))
    if 'ModalityLUTSequence' in ds or 'VOILUTSequence' in ds:
        raise ValueError('LUT 영상은 현재 지원하지 않습니다.')
    out.SOPInstanceUID = meta.MediaStorageSOPInstanceUID
    out.StudyInstanceUID = generate_uid()
    out.SeriesInstanceUID = generate_uid()
    out.PatientID = case_id
    out.PatientName = ''
    out.PatientIdentityRemoved = 'YES'
    out.DeidentificationMethod = 'Educational metadata allowlist; source screening required'
    out.PixelData = np.ascontiguousarray(pixels.astype(pixels.dtype.newbyteorder('<'))).tobytes()
    return out


def extract_metadata(ds):
    def first(key, default):
        value = ds.get(key, default)
        return float(value[0] if isinstance(value, pydicom.multival.MultiValue) else value)
    return dict(modality=str(ds.Modality), rows=int(ds.Rows), columns=int(ds.Columns),
                photometric_interpretation=str(ds.PhotometricInterpretation),
                rescale_slope=first('RescaleSlope', 1), rescale_intercept=first('RescaleIntercept', 0),
                window_center=first('WindowCenter', 0) if 'WindowCenter' in ds else None,
                window_width=first('WindowWidth', 1) if 'WindowWidth' in ds else None)


def render_upload_page(db, user_uid):
    st.header('DICOM 업로드')
    if not user_uid:
        st.error('로그인이 필요합니다.'); return
    uploaded = st.file_uploader('DICOM 파일', type=['dcm'])
    confirmed = st.checkbox('비식별 교육용 RSNA 영상이며 픽셀 내 개인정보가 없음을 확인했습니다.')
    if st.button('업로드', disabled=not (uploaded and confirmed)):
        path = None
        try:
            ds, pixels = validate_dicom(uploaded.name, uploaded.getvalue())
            case_id = uuid.uuid4().hex
            clean = anonymize_dicom(ds, pixels, case_id)
            ROOT.mkdir(parents=True, exist_ok=True)
            path = ROOT / f'{case_id}.dcm'
            clean.save_as(path, enforce_file_format=True)
            db.collection('dicoms').document(case_id).create(dict(
                dicom_id=case_id, storage_path=path.name, uploaded_by=user_uid,
                anonymized=True, metadata=extract_metadata(clean), detection_status='pending',
                review_status='unreviewed', current_revision=0, active_prediction_id=None,
                uploaded_at=firestore.SERVER_TIMESTAMP, updated_at=firestore.SERVER_TIMESTAMP))
            st.success(f'저장 완료: {case_id}')
        except Exception:
            # A network failure may have committed the document; retain the file for reconciliation.
            st.error('업로드 실패. 관리자에게 문의하세요. 저장 상태 확인 후 재시도하세요.')
