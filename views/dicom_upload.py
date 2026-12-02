import io
from datetime import datetime

import cv2
import numpy as np
import pandas as pd
import pydicom
import streamlit as st
from google.cloud.firestore_v1 import SERVER_TIMESTAMP
from google.cloud.firestore_v1.base_query import FieldFilter

from firebase_db import get_db
from firebase_storage import delete_file, upload_dicom, upload_png

PREVIEW_COLUMNS = ["파일", "환자id", "환자 이름", "성별/나이", "검사일", "모달리티", "촬영 방향", "픽셀 간격(mm)"]

# ==========================================
# 동작 함수
# ==========================================

def load_reviewer_candidates() -> list[dict]:
    """검토 담당자 목록을 조회해 반환하는 함수입니다.

    Firestore users 컬렉션에서 role이 'reviewer'인 사용자를
    [{"uid", "name"(display_name), "email"}, ...] 형태로 반환
    """
    try:
        docs = get_db().collection("users").where(filter=FieldFilter("role", "==", "reviewer")).stream()
        reviewers = [
            {"uid": d.id, "name": (d.to_dict() or {}).get("display_name", ""), "email": (d.to_dict() or {}).get("email", "")}
            for d in docs
        ]
    except Exception as e:
        st.error(f"검토 담당자 목록을 불러오지 못했습니다: {e}")
        return []
    return sorted(reviewers, key=lambda r: r["name"])


def _parse_age(age: str | None) -> int | None:
    """DICOM 나이 문자열("046Y", "006M" 등) → 나이(년, 정수)"""
    if not age:
        return None
    age = str(age).strip().upper()
    try:
        value = int(age[:-1]) if age[-1] in "YMWD" else int(age)
    except ValueError:
        return None
    unit = age[-1] if age[-1] in "YMWD" else "Y"
    return {"Y": value, "M": value // 12, "W": value // 52, "D": value // 365}[unit]


def _parse_date(date: str | None) -> datetime | None:
    """DICOM 날짜("20261102") → datetime"""
    try:
        return datetime.strptime(str(date).strip(), "%Y%m%d")
    except (TypeError, ValueError):
        return None


def _make_png(ds) -> bytes | None:
    """DICOM 픽셀 데이터를 8bit 그레이스케일 PNG 로 변환 (목록 미리보기용, 실패 시 None)"""
    try:
        pixels = ds.pixel_array.astype(np.float32)
        if pixels.ndim == 3 and pixels.shape[-1] not in (3, 4):  # 여러 프레임이면 첫 프레임
            pixels = pixels[0]
        slope = float(getattr(ds, "RescaleSlope", 1) or 1)
        intercept = float(getattr(ds, "RescaleIntercept", 0) or 0)
        pixels = pixels * slope + intercept
        lo, hi = np.percentile(pixels, (0.5, 99.5))
        img = np.clip((pixels - lo) / max(hi - lo, 1e-6) * 255, 0, 255).astype(np.uint8)
        if getattr(ds, "PhotometricInterpretation", "") == "MONOCHROME1":
            img = 255 - img
        ok, buf = cv2.imencode(".png", img)
        return buf.tobytes() if ok else None
    except Exception:
        return None


def parse_uploaded_files(files) -> tuple[list[dict], list[str]]:
    """업로드한 DICOM 파일들을 파싱해 (성공 목록, 오류 메시지 목록)을 반환하는 함수입니다.

    성공 목록 항목
      - 화면 미리보기용: PREVIEW_COLUMNS 의 키
      - 등록용: "_data"(파일 bytes), "_meta"(studies 문서에 넣을 dict)
    """
    parsed, errors = [], []
    for f in files:
        data = f.getvalue()
        try:
            ds = pydicom.dcmread(io.BytesIO(data), force=True)
        except Exception as e:
            errors.append(f"{f.name}: DICOM 파일을 읽을 수 없습니다. ({e})")
            continue
        if "PixelData" not in ds:
            errors.append(f"{f.name}: 영상 데이터(PixelData)가 없는 DICOM 파일입니다.")
            continue

        patient_name = str(ds.get("PatientName", "")).replace("^", " ").strip()
        patient_sex = str(ds.get("PatientSex", "")).strip()
        patient_age = _parse_age(ds.get("PatientAge"))
        study_date = _parse_date(ds.get("StudyDate"))
        spacing = ds.get("PixelSpacing") or ds.get("ImagerPixelSpacing")
        pixel_spacing = [float(v) for v in spacing][:2] if spacing else None

        meta = {
            "file_name": f.name,
            "patient_id": str(ds.get("PatientID", "")).strip(),
            "patient_name": patient_name,
            "patient_sex": patient_sex,
            "patient_age": patient_age,
            "study_date": study_date,
            "modality": str(ds.get("Modality", "")).strip(),
            "view_position": str(ds.get("ViewPosition", "")).strip(),
            "pixel_spacing": pixel_spacing,
        }
        parsed.append({
            "파일": f.name,
            "환자id": meta["patient_id"],
            "환자 이름": patient_name,
            "성별/나이": f"{patient_sex or '-'} / {f'{patient_age}세' if patient_age is not None else '-'}",
            "검사일": study_date.strftime("%Y-%m-%d") if study_date else "-",
            "모달리티": meta["modality"],
            "촬영 방향": meta["view_position"],
            "픽셀 간격(mm)": str(pixel_spacing) if pixel_spacing else "-",
            "_data": data,
            "_ds": ds,
            "_meta": meta,
        })
    return parsed, errors


def handle_register(parsed: list[dict] | None, reviewer_uid: str | None) -> None:
    """선택한 검토 담당자에게 배정하여 DICOM 검사를 등록하는 함수입니다.

    1. 로그인 사용자 / parsed / reviewer_uid 확인
    2. DICOM(.dcm)과 미리보기 PNG 를 Firebase Storage 에 업로드 → dcm_path, png_path
    3. Firestore studies 컬렉션에 문서 생성
    4. 진행률 표시 및 성공/실패 결과 메시지 출력
    """
    user = st.session_state.get("user")
    if not user:
        st.error("로그인이 필요합니다.")
        return
    if not parsed:
        st.error("등록할 DICOM 파일이 없습니다.")
        return
    if not reviewer_uid:
        st.error("검토 담당자를 선택해 주세요.")
        return

    try:
        db = get_db()
    except Exception as e:
        st.error(f"데이터베이스에 연결할 수 없습니다: {e}")
        return

    progress = st.progress(0.0, text="등록 준비 중...")
    succeeded, failed = [], []
    for i, item in enumerate(parsed):
        meta = item["_meta"]
        name = f"{meta['patient_id'] or 'unknown'}_{meta['study_date'].strftime('%Y%m%d') if meta['study_date'] else 'nodate'}"
        progress.progress(i / len(parsed), text=f"업로드 중 ({i + 1}/{len(parsed)}): {item['파일']}")

        uploaded = []  # 실패 시 되돌리기용
        try:
            dcm_path = upload_dicom(name, item["_data"])
            uploaded.append(dcm_path)

            png_bytes = _make_png(item["_ds"])
            png_path = upload_png(name, png_bytes) if png_bytes else None
            if png_path:
                uploaded.append(png_path)

            db.collection("studies").add({
                **meta,
                "dcm_path": dcm_path,
                "png_path": png_path,
                "registered_by": user["uid"],
                "reviewer": reviewer_uid,
                "status": "registered",
                "report": "",
                "created_at": SERVER_TIMESTAMP,
            })
            succeeded.append(item["파일"])
        except Exception as e:
            for path in uploaded:  # Storage 에 올라간 파일만 남지 않도록 정리
                try:
                    delete_file(path)
                except Exception:
                    pass
            failed.append(f"{item['파일']}: {e}")

    progress.progress(1.0, text="완료")
    if succeeded:
        st.success(f"{len(succeeded)}건 등록 완료: {', '.join(succeeded)}")
    for msg in failed:
        st.error(f"등록 실패 - {msg}")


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