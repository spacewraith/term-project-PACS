"""Firebase(Firestore / Storage) 연결 공용 모듈

사용법:
    from firebase_db import get_db, get_bucket, get_web_api_key

    db = get_db()
    doc = db.collection("users").document(uid).get()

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
