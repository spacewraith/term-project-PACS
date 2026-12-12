"""
Firebase와 관련된 함수를 작성한 파일입니다.

사용법:
collection은 표 하나이고("users", "studies" 등)
document는 표에 있는 하나의 행이라고 생각하시면 됩니다. ("users" 컬렉션에 있는 하나의 user에 대한 정보)

from firebase_db import get_db
from google.cloud.firestore_v1.base_query import FieldFilter

db = get_db()

컬렉션 객체 
    # 이름이 "studies"인 collection
    db.collection("studies")

document 하나 읽기 
    # studies 컬렉션의 id가 study_id인 document
    snap = db.collection("studies").document(study_id).get()
    study = {"study_id": snap.id, **snap.to_dict()} if snap.exists else None

조건 검색 
    # studies collection에서 "reviewer" 필드가 uid와 같은 document들
    query = get_db().collection("studies").where(filter=FieldFilter("reviewer", "==", uid))
    studies = [{"study_id": d.id, **d.to_dict()} for d in query.stream()]

하위 컬렉션 읽기 (collection 안에 있는 collection)
    # studies collection 안에 id가 study_id인 문서가 가진 annotations collection
    
    docs = get_db().collection("studies").document(study_id).collection("annotations").stream()
    annotations = [{"annotation_id": d.id, **d.to_dict()} for d in docs]

추가 (ID 자동 생성)
    # studies collection에 "patient_id" 필드가 "PT-0001", "status" 필드가 "registered"인 document를 추가
    _, ref = get_db().collection("studies").add({"patient_id": "PT-0001", "status": "registered"})
    new_id = ref.id

[추가 (ID 지정, 같은 ID가 있으면 덮어씀)]
    # users collection에 id가 uid인 document 추가
    get_db().collection("users").document(uid).set({"email": email, "display_name": name, "role": "registrar"})

[일부 필드 수정]
    # studies collection에서 id가 study_id인 document의 report와 status 필드 수정 
    get_db().collection("studies").document(study_id).update({"report": text, "status": "reviewed"})

[삭제]
    # studies의 하위 collection인 annotations에서 document 하나 삭제
    get_db().collection("studies").document(study_id).collection("annotations").document(annotation_id).delete()

[Storage 버킷] (DICOM/PNG 파일 저장은 firebase_storage.py 사용)
    from firebase_db import get_bucket
    bucket = get_bucket()

설정값은 .streamlit/secrets.toml 의 [firebase] 섹션에서 읽습니다.
    web_api_key          : Firebase 웹 API 키 (Authentication REST API용)
    service_account_path : 서비스 계정 키 JSON 경로 (app.py 가 있는 폴더 기준)
    storage_bucket       : Storage 버킷 이름 (예: "프로젝트ID.firebasestorage.app")
"""

from pathlib import Path

import firebase_admin
import streamlit as st
from firebase_admin import credentials, firestore, storage

PROJECT_ROOT = Path(__file__).resolve().parent


def get_web_api_key() -> str:
    """secrets.toml 에서 Firebase 웹 API 키를 읽어 반환"""
    return st.secrets["firebase"]["web_api_key"]


@st.cache_resource
def _init_app() -> firebase_admin.App:
    """Firebase Admin SDK 를 한 번만 초기화 (Streamlit rerun 시 재초기화하지 않음)"""
    if firebase_admin._apps:
        return firebase_admin.get_app()

    conf = st.secrets["firebase"]
    key_path = Path(conf.get("service_account_path", "serviceAccountKey.json"))
    if not key_path.is_absolute():
        key_path = PROJECT_ROOT / key_path
    if not key_path.exists():
        raise FileNotFoundError(
            f"서비스 계정 키 파일을 찾을 수 없습니다: {key_path}\n"
            "README 의 실행방법 1번을 참고해 serviceAccountKey.json 을 프로젝트 루트에 두세요."
        )

    options = {}
    if conf.get("storage_bucket"):
        options["storageBucket"] = conf["storage_bucket"]
    return firebase_admin.initialize_app(credentials.Certificate(str(key_path)), options)


def get_db():
    """Firestore 클라이언트 반환"""
    _init_app()
    return firestore.client()


def get_bucket():
    """Storage 버킷 반환 (secrets.toml 의 storage_bucket 필요)"""
    _init_app()
    if not st.secrets["firebase"].get("storage_bucket"):
        raise KeyError("secrets.toml 의 [firebase] storage_bucket 이 설정되지 않았습니다.")
    return storage.bucket()
