"""Firebase(Firestore) 연결 공용 모듈

사용법:
    from firebase_db import get_db, get_web_api_key

    db = get_db()
    doc = db.collection("users").document(uid).get()

설정값은 .streamlit/secrets.toml 의 [firebase] 섹션에서 읽습니다.
    web_api_key          : Firebase 웹 API 키 (Authentication REST API용)
    service_account_path : 서비스 계정 키 JSON 경로 (app.py 가 있는 폴더 기준)
"""

from pathlib import Path

import firebase_admin
import streamlit as st
from firebase_admin import credentials, firestore

PROJECT_ROOT = Path(__file__).resolve().parent


def get_web_api_key() -> str:
    """secrets.toml 에서 Firebase 웹 API 키를 읽어 반환"""
    return st.secrets["firebase"]["web_api_key"]


@st.cache_resource
def get_db():
    """Firebase Admin SDK 를 한 번만 초기화하고 Firestore 클라이언트를 반환

    st.cache_resource 덕분에 Streamlit 이 rerun 되어도 재초기화하지 않습니다.
    """
    if not firebase_admin._apps:
        key_path = Path(st.secrets["firebase"].get("service_account_path", "serviceAccountKey.json"))
        if not key_path.is_absolute():
            key_path = PROJECT_ROOT / key_path
        if not key_path.exists():
            raise FileNotFoundError(
                f"서비스 계정 키 파일을 찾을 수 없습니다: {key_path}\n"
                "README 의 실행방법 1번을 참고해 serviceAccountKey.json 을 프로젝트 루트에 두세요."
            )
        firebase_admin.initialize_app(credentials.Certificate(str(key_path)))
    return firestore.client()
