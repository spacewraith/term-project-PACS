"""Firebase Authentication / Firestore REST API 공용 모듈

서비스 계정(Admin SDK) 대신 웹 API 키 + 로그인한 사용자의 ID 토큰으로 접근합니다.
따라서 Firestore 보안 규칙이 그대로 적용됩니다.

사용 예)
    from firebase_rest import sign_in, sign_up, get_doc, set_doc, query_docs

    data = sign_in(email, password)            # {"localId", "idToken", "refreshToken", ...}
    token = data["idToken"]
    user = get_doc("users", data["localId"], token)   # dict 또는 None
    set_doc("users", uid, {"role": "admin"}, token)
    docs = query_docs("users", "role", "==", "reviewer", token)  # [{"id": ..., **fields}, ...]
"""

import re
from datetime import datetime, timezone

import requests
import streamlit as st

AUTH_URL = "https://identitytoolkit.googleapis.com/v1/accounts"
TIMEOUT = 10


class FirebaseError(Exception):
    """Firebase REST API 오류. code 에 Firebase 오류 코드(예: EMAIL_EXISTS)가 담김"""

    def __init__(self, code: str, message: str = ""):
        super().__init__(message or code)
        self.code = code


def _conf():
    return st.secrets["firebase"]


def _api_key() -> str:
    return _conf()["web_api_key"]


def _project_id() -> str:
    conf = _conf()
    if conf.get("project_id"):
        return conf["project_id"]
    # storage_bucket("<프로젝트ID>.firebasestorage.app")에서 프로젝트 ID 추출
    bucket = conf.get("storage_bucket", "")
    if bucket:
        return bucket.split(".")[0]
    raise KeyError("secrets.toml 의 [firebase] project_id 가 설정되지 않았습니다.")


def _docs_url() -> str:
    return f"https://firestore.googleapis.com/v1/projects/{_project_id()}/databases/(default)/documents"


def _request(method: str, url: str, id_token: str | None = None, **kwargs) -> dict | list:
    headers = {"Authorization": f"Bearer {id_token}"} if id_token else {}
    params = {"key": _api_key(), **kwargs.pop("params", {})}
    try:
        res = requests.request(method, url, headers=headers, params=params, timeout=TIMEOUT, **kwargs)
    except requests.RequestException as e:
        raise FirebaseError("NETWORK_ERROR", "서버에 연결할 수 없습니다. 네트워크를 확인해 주세요.") from e
    try:
        data = res.json()
    except ValueError:
        data = {}
    if res.status_code >= 400:
        err = data[0] if isinstance(data, list) and data else data
        err = err.get("error", {}) if isinstance(err, dict) else {}
        message = err.get("message", "")
        # Auth 는 message 에 "EMAIL_EXISTS" 같은 코드가, Firestore 는 status 에 "NOT_FOUND" 같은 코드가 담김
        first = message.split(" ")[0]
        code = first if re.fullmatch(r"[A-Z_]+", first) else (err.get("status") or f"HTTP_{res.status_code}")
        raise FirebaseError(code, message or code)
    return data


# ==========================================
# Authentication
# ==========================================

def sign_in(email: str, password: str) -> dict:
    """이메일/비밀번호 로그인 → {"localId", "email", "idToken", "refreshToken", ...}"""
    return _request(
        "POST", f"{AUTH_URL}:signInWithPassword",
        json={"email": email, "password": password, "returnSecureToken": True},
    )


def sign_up(email: str, password: str) -> dict:
    """계정 생성 → {"localId", "email", "idToken", "refreshToken", ...}
    이미 있는 이메일이면 FirebaseError(code="EMAIL_EXISTS")"""
    return _request(
        "POST", f"{AUTH_URL}:signUp",
        json={"email": email, "password": password, "returnSecureToken": True},
    )


def delete_account(id_token: str) -> None:
    """ID 토큰 주인의 계정 삭제 (회원가입 중 오류 시 롤백용)"""
    _request("POST", f"{AUTH_URL}:delete", json={"idToken": id_token})


# ==========================================
# Firestore 값 변환 (REST 형식 <-> 파이썬)
# ==========================================

def _encode(value) -> dict:
    if value is None:
        return {"nullValue": None}
    if isinstance(value, bool):
        return {"booleanValue": value}
    if isinstance(value, int):
        return {"integerValue": str(value)}
    if isinstance(value, float):
        return {"doubleValue": value}
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return {"timestampValue": value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")}
    if isinstance(value, (list, tuple)):
        return {"arrayValue": {"values": [_encode(v) for v in value]}}
    if isinstance(value, dict):
        return {"mapValue": {"fields": {k: _encode(v) for k, v in value.items()}}}
    return {"stringValue": str(value)}


def _decode(value: dict):
    kind, v = next(iter(value.items()))
    if kind == "integerValue":
        return int(v)
    if kind == "timestampValue":
        return datetime.fromisoformat(v.replace("Z", "+00:00"))
    if kind == "arrayValue":
        return [_decode(x) for x in v.get("values", [])]
    if kind == "mapValue":
        return _decode_fields(v.get("fields", {}))
    if kind == "nullValue":
        return None
    return v  # stringValue, booleanValue, doubleValue 등


def _decode_fields(fields: dict) -> dict:
    return {k: _decode(v) for k, v in fields.items()}


# ==========================================
# Firestore 문서
# ==========================================

def get_doc(collection: str, doc_id: str, id_token: str | None = None) -> dict | None:
    """문서 조회 → 필드 dict (없으면 None)"""
    try:
        data = _request("GET", f"{_docs_url()}/{collection}/{doc_id}", id_token)
    except FirebaseError as e:
        if e.code == "NOT_FOUND":
            return None
        raise
    return _decode_fields(data.get("fields", {}))


def set_doc(collection: str, doc_id: str, data: dict, id_token: str | None = None) -> None:
    """문서 생성/덮어쓰기"""
    _request(
        "PATCH", f"{_docs_url()}/{collection}/{doc_id}", id_token,
        json={"fields": {k: _encode(v) for k, v in data.items()}},
    )


def delete_doc(collection: str, doc_id: str, id_token: str | None = None) -> None:
    """문서 삭제"""
    _request("DELETE", f"{_docs_url()}/{collection}/{doc_id}", id_token)


_OPS = {"==": "EQUAL", "!=": "NOT_EQUAL", "<": "LESS_THAN", "<=": "LESS_THAN_OR_EQUAL",
        ">": "GREATER_THAN", ">=": "GREATER_THAN_OR_EQUAL"}


def query_docs(collection: str, field: str | None = None, op: str = "==", value=None,
               id_token: str | None = None, limit: int | None = None) -> list[dict]:
    """컬렉션 조회 (field 가 None 이면 전체) → [{"id": 문서ID, **필드}, ...]"""
    query = {"from": [{"collectionId": collection}]}
    if field:
        query["where"] = {"fieldFilter": {"field": {"fieldPath": field}, "op": _OPS[op], "value": _encode(value)}}
    if limit:
        query["limit"] = limit
    rows = _request("POST", f"{_docs_url()}:runQuery", id_token, json={"structuredQuery": query})
    return [
        {"id": r["document"]["name"].rsplit("/", 1)[-1], **_decode_fields(r["document"].get("fields", {}))}
        for r in rows if "document" in r
    ]
