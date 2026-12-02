"""Firebase Storage 공용 모듈 (DICOM / PNG 이미지 저장)

Storage 경로 규칙 (Firestore studies 문서에 이 경로를 저장)
    DICOM : dicom/<파일이름>.dcm   → studies.dcm_path
    PNG   : png/<파일이름>.png     → studies.png_path (미리보기 등)

사용 예)
    from firebase_storage import upload_dicom, upload_png, download_to_local, read_bytes

    dcm_path = upload_dicom(uploaded_file.name, uploaded_file.getvalue())   # "dicom/xxx.dcm"
    local = download_to_local(dcm_path)        # data/dicom/xxx.dcm (pydicom.dcmread(local) 가능)
    png_path = upload_png("xxx", png_bytes)    # "png/xxx.png"
    png_bytes = read_bytes(png_path)           # st.image(png_bytes) 가능

다운로드한 파일은 로컬 data/ 폴더에 캐시합니다. (.gitignore 에 data/ 등록됨)
"""

import re
import uuid
from pathlib import Path

from firebase_db import PROJECT_ROOT, get_bucket

LOCAL_CACHE_DIR = PROJECT_ROOT / "data"

DICOM_PREFIX = "dicom"
PNG_PREFIX = "png"


def _safe_name(name: str) -> str:
    """경로 조작(../ 등)을 막고 Storage 에 안전한 파일 이름으로 변환"""
    stem = Path(name).stem
    stem = re.sub(r"[^0-9A-Za-z가-힣._-]", "_", stem).strip("._") or "file"
    return stem


def _unique_path(prefix: str, name: str, ext: str) -> str:
    """같은 이름의 파일이 이미 있으면 덮어쓰지 않도록 짧은 고유값을 붙인 경로 생성"""
    bucket = get_bucket()
    path = f"{prefix}/{_safe_name(name)}{ext}"
    if bucket.blob(path).exists():
        path = f"{prefix}/{_safe_name(name)}_{uuid.uuid4().hex[:8]}{ext}"
    return path


def upload_bytes(path: str, data: bytes, content_type: str) -> str:
    """임의의 경로에 바이트 데이터 업로드 후 경로 반환"""
    blob = get_bucket().blob(path)
    blob.upload_from_string(data, content_type=content_type)
    return path


def upload_dicom(file_name: str, data: bytes) -> str:
    """DICOM 파일 업로드 → Storage 경로("dicom/xxx.dcm") 반환"""
    path = _unique_path(DICOM_PREFIX, file_name, ".dcm")
    return upload_bytes(path, data, "application/dicom")


def upload_png(file_name: str, data: bytes) -> str:
    """PNG 이미지 업로드 → Storage 경로("png/xxx.png") 반환"""
    path = _unique_path(PNG_PREFIX, file_name, ".png")
    return upload_bytes(path, data, "image/png")


def read_bytes(path: str) -> bytes:
    """Storage 파일을 바이트로 읽기 (로컬 캐시가 있으면 캐시 사용)"""
    return download_to_local(path).read_bytes()


def download_to_local(path: str) -> Path:
    """Storage 파일을 data/<path> 로 내려받아 로컬 경로 반환 (이미 있으면 재사용)"""
    local = (LOCAL_CACHE_DIR / path).resolve()
    if LOCAL_CACHE_DIR.resolve() not in local.parents:
        raise ValueError(f"잘못된 Storage 경로입니다: {path}")
    if not local.exists():
        local.parent.mkdir(parents=True, exist_ok=True)
        get_bucket().blob(path).download_to_filename(str(local))
    return local


def delete_file(path: str) -> None:
    """Storage 파일과 로컬 캐시 삭제"""
    blob = get_bucket().blob(path)
    if blob.exists():
        blob.delete()
    local = LOCAL_CACHE_DIR / path
    if local.exists():
        local.unlink()
