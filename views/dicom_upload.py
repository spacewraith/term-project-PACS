import io
import re
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pydicom
import streamlit as st
from google.cloud.firestore_v1.base_query import FieldFilter

from firebase_db import get_db

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
PREVIEW_COLUMNS = ["파일", "환자id", "환자 이름", "성별/나이", "검사일", "모달리티", "촬영 방향", "픽셀 간격(mm)"]

# ==========================================
# DICOM 값 변환 도우미
# ==========================================

def _text(ds, keyword: str, default: str = "") -> str:
    value = ds.get(keyword, None)
    text = str(value).strip() if value is not None else ""
    return text or default


def _parse_date(value: str):
    """'20261102' → datetime(2026, 11, 2, UTC)"""
    digits = re.sub(r"\D", "", value or "")[:8]
    if len(digits) != 8:
        return None
    try:
        return datetime(int(digits[:4]), int(digits[4:6]), int(digits[6:8]), tzinfo=timezone.utc)
    except ValueError:
        return None


def _parse_age(age: str, birth, study):
    """'046Y' → 46. 없으면 생년월일과 검사일로 계산"""
    m = re.match(r"^\s*(\d{1,3})\s*([YMWD]?)", (age or "").upper())
    if m:
        n, unit = int(m.group(1)), m.group(2) or "Y"
        return {"Y": n, "M": n // 12, "W": n // 52, "D": n // 365}[unit]
    if birth and study:
        return max(0, study.year - birth.year - ((study.month, study.day) < (birth.month, birth.day)))
    return None


def _pixel_spacing(ds):
    """[세로 간격, 가로 간격] mm (X-ray는 ImagerPixelSpacing에만 있는 경우가 많음)"""
    for keyword in ("PixelSpacing", "ImagerPixelSpacing"):
        value = ds.get(keyword, None)
        try:
            if value is not None and len(value) >= 2:
                return [float(value[0]), float(value[1])]
        except (TypeError, ValueError):
            continue
    return None


# ==========================================
# 동작 함수
# ==========================================

def load_reviewer_candidates() -> list[dict]:
    """검토자 목록: [{"uid", "name", "email"}, ...]"""
    query = get_db().collection("users").where(filter=FieldFilter("role", "==", "reviewer"))
    reviewers = []
    for d in query.stream():
        u = d.to_dict() or {}
        reviewers.append({"uid": d.id, "name": u.get("display_name") or u.get("email"), "email": u.get("email", "")})
    return sorted(reviewers, key=lambda r: r["name"] or "")


def parse_uploaded_files(files) -> tuple[list[dict], list[str]]:
    """업로드한 DICOM 파일들을 읽어 (성공 목록, 오류 메시지 목록)을 반환

    성공 항목: 미리보기용 키(PREVIEW_COLUMNS) + "_data"(파일 bytes) + "_meta"(studies 문서에 넣을 dict)
    """
    parsed, errors = [], []
    for f in files:
        data = f.getvalue()
        try:
            ds = pydicom.dcmread(io.BytesIO(data), force=True)
            if "PixelData" not in ds:
                raise ValueError("영상(PixelData)이 없는 DICOM입니다.")
        except Exception as e:
            errors.append(f"{f.name}: DICOM 파일을 읽을 수 없습니다 ({e})")
            continue

        study_date = None
        for keyword in ("StudyDate", "SeriesDate", "AcquisitionDate", "ContentDate"):
            study_date = _parse_date(_text(ds, keyword))
            if study_date:
                break
        birth = _parse_date(_text(ds, "PatientBirthDate"))
        sex = _text(ds, "PatientSex").upper()[:1]
        name = " ".join(p for p in _text(ds, "PatientName").split("^") if p.strip()) or "(이름 없음)"

        meta = {
            "patient_id": _text(ds, "PatientID", "UNKNOWN"),
            "patient_name": name,
            "patient_sex": sex if sex in ("M", "F", "O") else "",
            "patient_age": _parse_age(_text(ds, "PatientAge"), birth, study_date),
            "study_date": study_date,
            "modality": _text(ds, "Modality"),
            "view_position": _text(ds, "ViewPosition").upper(),
            "pixel_spacing": _pixel_spacing(ds),
        }
        age = meta["patient_age"]
        parsed.append(
            {
                "파일": f.name,
                "환자id": meta["patient_id"],
                "환자 이름": meta["patient_name"],
                "성별/나이": f"{meta['patient_sex'] or '-'} / {f'{age}세' if age is not None else '-'}",
                "검사일": study_date.strftime("%Y-%m-%d") if study_date else "-",
                "모달리티": meta["modality"] or "-",
                "촬영 방향": meta["view_position"] or "-",
                "픽셀 간격(mm)": str(meta["pixel_spacing"]) if meta["pixel_spacing"] else "없음",
                "_data": data,
                "_meta": meta,
            }
        )
    return parsed, errors


def _save_dicom_file(filename: str, data: bytes) -> str:
    """data/dicom/파일이름.dcm 으로 저장하고 dcm_path("dicom/파일이름.dcm")를 반환

    같은 이름의 다른 파일이 있으면 _2, _3 ... 을 붙인다. (내용이 같으면 그 파일을 그대로 사용)
    """
    stem = re.sub(r"[^\w.\-]", "_", Path(filename).stem) or "image"
    rel, n = f"dicom/{stem}.dcm", 1
    while (DATA_DIR / rel).exists():
        if (DATA_DIR / rel).read_bytes() == data:
            return rel
        n += 1
        rel = f"dicom/{stem}_{n}.dcm"
    (DATA_DIR / rel).parent.mkdir(parents=True, exist_ok=True)
    (DATA_DIR / rel).write_bytes(data)
    return rel


def handle_register(parsed: list[dict] | None, reviewer_uid: str | None) -> None:
    """선택한 검토자에게 배정하여 DICOM 검사를 등록

    1. 로그인 사용자 / parsed / reviewer_uid 확인
    2. DICOM 파일을 data/dicom 에 저장하고 dcm_path 확보
    3. Firestore studies 에 문서 생성
    4. 진행률 표시 후 결과 메시지
    """
    user = st.session_state.get("user")
    if not user:
        st.error("로그인이 필요합니다.")
        return
    if not parsed or not reviewer_uid:
        st.error("파일과 검토자를 선택하세요.")
        return

    db = get_db()
    done, failed = 0, []
    progress = st.progress(0.0, text="등록 중...")
    for i, item in enumerate(parsed):
        try:
            dcm_path = _save_dicom_file(item["파일"], item["_data"])
            db.collection("studies").add(
                {
                    **item["_meta"],
                    "dcm_path": dcm_path,
                    "registered_by": user["uid"],
                    "reviewer": reviewer_uid,
                    "status": "registered",
                    "report": "",
                }
            )
            done += 1
        except Exception as e:
            failed.append(f"{item['파일']}: {e}")
        progress.progress((i + 1) / len(parsed), text=f"등록 중... ({i + 1}/{len(parsed)})")
    progress.empty()

    if failed:
        for msg in failed:
            st.error(msg)
        if done:
            st.success(f"{done}건은 등록되었습니다.")
        return

    # 모두 성공하면 업로드 칸을 비우고 결과 메시지 표시
    st.session_state["upload_flash"] = f"{done}건을 등록했습니다. 영상 리스트에서 확인하세요."
    st.session_state["uploader_key"] = st.session_state.get("uploader_key", 0) + 1
    st.rerun()


# ==========================================
# UI 외형 렌더링
# ==========================================

def render_dicom_upload_ui() -> None:
    st.markdown('<div class="list-page-title">DICOM 등록</div>', unsafe_allow_html=True)
    st.markdown('<div class="page-subtitle">흉부 X-ray DICOM 파일을 올리고 검토자를 배정합니다</div>',
                unsafe_allow_html=True)

    flash = st.session_state.pop("upload_flash", None)
    if flash:
        st.success(flash)

    try:
        reviewers = load_reviewer_candidates() or []
    except Exception as e:
        st.error(f"검토자 목록을 불러오지 못했습니다: {e}")
        reviewers = []
    if not reviewers:
        st.warning("검토자 계정이 없습니다. 관리자에게 검토자 지정을 요청하세요.")

    left, right = st.columns([1, 1.5], gap="large")

    # 좌측: 파일 업로드 + 검토자 배정
    with left:
        with st.container(border=True):
            st.markdown('<div class="box-heading">1. 파일 선택</div>', unsafe_allow_html=True)
            files = st.file_uploader(
                "DICOM 파일 (.dcm, 여러 개 선택 가능)",
                accept_multiple_files=True,
                key=f"dicom_uploader_{st.session_state.get('uploader_key', 0)}",
            )

            st.markdown('<div class="box-heading" style="margin-top:0.8rem">2. 검토자 배정</div>',
                        unsafe_allow_html=True)
            reviewer_uid = None
            if reviewers:
                reviewer_map = {
                    r["uid"]: f"{r.get('name', r['uid'])} ({r.get('email', '')})".strip()
                    for r in reviewers
                }
                reviewer_uid = st.selectbox(
                    "검토자",
                    options=list(reviewer_map.keys()),
                    format_func=lambda uid: reviewer_map[uid],
                    label_visibility="collapsed",
                )

    parsed_result = parse_uploaded_files(files or [])
    parsed, errors = parsed_result if parsed_result else ([], [])

    with right:
        with st.container(border=True):
            st.markdown(f'<div class="box-heading">메타데이터 미리보기 · {len(parsed)}건</div>',
                        unsafe_allow_html=True)

            for msg in errors:
                st.error(msg)

            if parsed:
                st.dataframe(
                    pd.DataFrame(parsed).reindex(columns=PREVIEW_COLUMNS),
                    use_container_width=True,
                    hide_index=True,
                )
                if any(p["_meta"]["modality"] not in ("CR", "DX") for p in parsed):
                    st.info("일반 X-ray(CR/DX)가 아닌 파일이 섞여 있습니다. 그대로 등록할 수는 있습니다.")
                if any(not p["_meta"]["pixel_spacing"] for p in parsed):
                    st.info("픽셀 간격 정보가 없는 파일은 길이가 mm 대신 픽셀 단위로 표시됩니다.")
            else:
                st.dataframe(pd.DataFrame(columns=PREVIEW_COLUMNS), use_container_width=True, hide_index=True)
                st.caption("파일을 올리면 여기에 DICOM 정보가 표시됩니다.")

            if st.button(
                f"등록 ({len(parsed)}건)" if parsed else "등록",
                type="primary",
                use_container_width=True,
                disabled=not (parsed and reviewer_uid),
                key="btn_register",
            ):
                handle_register(parsed=parsed, reviewer_uid=reviewer_uid)
