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

[uid → 이름]
    names = get_user_names()          # {"uid1": "홍길동", ...}
    names.get(study["reviewer"], "-")

"""

from pathlib import Path

import firebase_admin
import streamlit as st
from firebase_admin import credentials, firestore

PROJECT_ROOT = Path(__file__).resolve().parent


@st.cache_resource(show_spinner=False)
def get_db():
    """Firestore 클라이언트 (앱 전체에서 한 번만 초기화)"""
    if not firebase_admin._apps:
        # secrets.toml에 경로가 있으면 사용, 없으면 app.py 옆의 serviceAccountKey.json
        try:
            key_path = st.secrets["firebase"]["service_account_path"]
        except Exception:
            key_path = "serviceAccountKey.json"
        cred = credentials.Certificate(str(PROJECT_ROOT / key_path))
        firebase_admin.initialize_app(cred)
    return firestore.client()


def get_web_api_key() -> str:
    """로그인(REST API)에 필요한 웹 API 키"""
    return st.secrets["firebase"]["web_api_key"]


def get_user_names() -> dict[str, str]:
    """uid → 이름(display_name) 사전. registered_by, reviewer를 화면에 이름으로 보여줄 때 사용"""
    names = {}
    for d in get_db().collection("users").stream():
        data = d.to_dict() or {}
        names[d.id] = data.get("display_name") or data.get("email") or d.id
    return names
