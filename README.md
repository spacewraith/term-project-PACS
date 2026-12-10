# term-project-PACS
흉부 X-ray DICOM 영상을 등록·조회하고, 판독문을 작성하는 교육용 웹 PACS입니다.

**기술 스택**: Streamlit, Firebase (Authentication, Firestore), pydicom, OpenCV, Ultralytics YOLO

**주요 기능**: 역할별 로그인 · DICOM 등록 및 목록 조회 · 영상 뷰어(확대, 이동, Window, 밝기/대비, 회전) · 길이 측정 · 병변 주석 · 판독문 작성 · AI 폐렴 위치 탐지

## 실행방법(Windows 기준)
1. serviceAccountKey.json파일을 프로젝트 루트 디렉토리로 복사
2. .streamlit/secrets.toml.example를 복사해 .streamlit/secrets.toml 파일 생성후 web_api_key 복사
3. ai 모델을 best.pt라는 이름으로 models/에 비치
4. 터미널 상에서 프로젝트 폴더로 이동 후 다음과 같이 입력
```bash 
python -m venv .venv    # 가상환경 생성
.venv\Scripts\activate  # 가상환경 활성화
pip install -r requirements.txt # 필요 라이브러리 설치
streamlit run app.py # streamlit 웹서버 시작
``` 

(에러가 발생할 경우 powershell의 정책 문제 때문일 가능성이 큽니다. 그럴 때는 아래와 같은 명령어를 입력해 주세요)

``` bash
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

**`serviceAccountKey.json`, `.streamlit/secrets.toml`, `data/` 폴더는 절대 GitHub에 올리지 마세요!**

## 파일 구조
```
term-project-PACS/
├── app.py                      # 프로그램 시작점: page 값에 따라 화면 전환
├── firebase_db.py              # Firebase 연결 (get_db, get_web_api_key) - 모든 페이지 공용
├── db_test.py                  # Firebase 연결 확인용 스크립트 (python db_test.py)
├── requirements.txt            # 설치할 라이브러리 목록
├── README.md
├── .gitignore
├── serviceAccountKey.json      # Firebase 서비스 계정 키 (GitHub 업로드 금지)
│
├── .streamlit/
│   └── secrets.toml.example    # 설정 예시 → 복사해서 secrets.toml로 사용
│
├── views/                      # 화면별 코드 (동작 함수 + UI 렌더링)
│   ├── auth_login.py           # 로그인 페이지
│   ├── auth_signup.py          # 회원가입 페이지
│   ├── dicom_list.py           # 영상 리스트 (필터, 미리보기, 정보 표시)
│   ├── dicom_detail.py         # 영상 상세 (뷰어 도구, 주석, 판독문, AI 추론)
│   ├── dicom_upload.py         # DICOM 등록
│   └── admin.py                # 관리 (사용자 역할, 검토 담당자 배정)
│
├── models/
│   └── best.pt                 # 폐렴 탐지 YOLO 모델
│
└── images/                     # 화면에 사용하는 이미지
├── data/                       # GitHub 업로드 금지
│   └── dicom/                  # 업로드된 DICOM 파일 저장 위치
```

## Database 구조
```mermaid
erDiagram
    users ||--o{ studies : "registered_by (등록)"
    users ||--o{ studies : "reviewer (검토)"
    studies ||--o{ annotations : "하위 컬렉션"

    users {
        string uid PK "문서 ID = 로그인 계정 uid"
        string email
        string display_name
        string role "registrar / reviewer / admin"
    }

    studies {
        string study_id PK "문서 ID (자동 생성)"
        string patient_id
        string patient_name
        string patient_sex
        int patient_age
        timestamp study_date
        string modality
        string view_position
        array pixel_spacing
        string dcm_path
        string registered_by FK "users.uid"
        string reviewer FK "users.uid"
        string status "registered / in_review / reviewed"
        string report
    }

    annotations {
        string annotation_id PK "문서 ID (자동 생성)"
        string type "rect / ellipse / arrow / line"
        array points "[{x, y}, {x, y}]"
        string label
        float length_mm
        string memo
        string color
    }
```

### 경로

```
users/{uid}
studies/{study_id}
    └── annotations/{annotation_id}     ← studies 문서 안의 하위 컬렉션
```

### users

| 필드 | 타입 | 설명 |
|---|---|---|
| (문서 ID) | string | 로그인 계정 uid (Firebase Authentication) |
| email | string | 이메일 |
| display_name | string | 이름 |
| role | string | `registrar`(등록자) / `reviewer`(검토자) / `admin`(관리자) |

### studies

| 필드 | 타입 | 설명 | DICOM 태그 |
|---|---|---|---|
| (문서 ID) | string | 자동 생성 | |
| patient_id | string | 환자 ID | (0010,0020) |
| patient_name | string | 환자 이름 | (0010,0010) |
| patient_sex | string | 성별 `M` / `F` / `O` | (0010,0040) |
| patient_age | number | 나이 | (0010,1010) |
| study_date | timestamp | 검사일 | (0008,0020) |
| modality | string | `CR` / `DX` 등 | (0008,0060) |
| view_position | string | `PA` / `AP` / `LATERAL` | (0018,5101) |
| pixel_spacing | array | `[세로, 가로]` mm, 길이 측정용 | (0028,0030) / (0018,1164) |
| dcm_path | string | DICOM 파일 경로 (`dicom/파일이름.dcm`) | |
| registered_by | string | 등록한 사용자 uid → `users` | |
| reviewer | string | 검토 담당자 uid → `users` | |
| status | string | `registered`(판독 대기) / `in_review`(판독 중) / `reviewed`(판독 완료) | |
| report | string | 판독문 | |

### studies/{study_id}/annotations

| 필드 | 타입 | 설명 |
|---|---|---|
| (문서 ID) | string | 자동 생성 |
| type | string | `rect`(사각형) / `ellipse`(타원) / `arrow`(화살표) / `line`(길이 측정) |
| points | array | `[{"x": .., "y": ..}, {"x": .., "y": ..}]` 원본 영상 픽셀 좌표 |
| label | string | `pneumonia`, `nodule`, `mass`, `consolidation`, `effusion`, `pneumothorax`, `cardiomegaly`, `measurement`, `other` |
| length_mm | number / null | 길이 측정 결과 (`line`일 때만) |
| memo | string | 메모 (AI 추론 결과는 `AI 추론 (신뢰도 0.87)`) |
| color | string | 색상 (`#FF3B30`) |

### 상태(status) 변화

```
등록 ──▶ registered (판독 대기)
           │  첫 주석 저장
           ▼
         in_review (판독 중)
           │  판독문 저장
           ▼
         reviewed (판독 완료)
```

## Session State 키 목록
`st.session_state`는 페이지 간에 값을 주고받는 저장소입니다.
아래 키 이름과 값 형태를 지켜 주세요. (새 키를 추가하면 이 표에도 추가)

### 공통 (app.py)

| 키 | 타입 | 예시 | 설정하는 곳 → 사용하는 곳 |
|---|---|---|---|
| `page` | str | `"login"` / `"signup"` / `"list"` / `"detail"` / `"upload"` / `"admin"` | 모든 화면 이동 함수 → `app.py` |
| `user` | dict | `{"uid": "abc123", "email": "a@b.com", "display_name": "홍길동", "role": "reviewer"}` | 로그인 → 모든 화면 (없으면 로그인 안 한 상태) |

### 회원가입 (auth_signup.py)

| 키 | 타입 | 예시 | 설명 |
|---|---|---|---|
| `email_check` | bool | `True` | 이메일 중복확인 통과 여부 |
| `email_checked_value` | str | `"a@b.com"` | 중복확인한 이메일 (확인 후 이메일을 바꿨는지 비교용) |

### 영상 리스트 (dicom_list.py)

| 키 | 타입 | 예시 | 설명 |
|---|---|---|---|
| `filter_conditions` | dict | `{"patient_name": "hong", "start_date": date(2026,11,1), "end_date": date(2026,11,30), "modality": "DX", "view_position": None, "status": "registered"}` | 리스트 필터 조건 (`"전체"`는 `None`, 필터 없음은 `{}`) |
| `selected_study` | str | `"aB3dE5fG7hI9"` | 상세 보기로 넘길 검사 문서 ID → 상세 화면에서 사용 |

### 영상 상세 (dicom_detail.py)

| 키 | 타입 | 예시 | 설명 |
|---|---|---|---|
| `active_tool` | str / None | `"zoom"` / `"pan"` / `"measure"` / `"brightness"` / `"contrast"` / `"transform"` / `"window"` / `"draw"` | 선택된 도구 (없으면 `None`) |
| `pending_points` | list | `[(133.0, 133.0), (200.0, 200.0)]` | 측정/그리기용으로 지정한 점 (원본 픽셀 좌표, 최대 2개) |
| `viewer` | dict | 아래 참고 | 영상 보기 상태 |
| `viewer_study_id` | str | `"aB3dE5fG7hI9"` | `viewer`가 어떤 검사의 상태인지 (다른 검사를 열면 초기화) |
| `show_annotations` | bool | `True` | 주석 표시 체크박스 |

`viewer` 내용:
```python
{
    "zoom": 1.0,              # 배율 1.0 ~ 8.0
    "pan_x": 0.5, "pan_y": 0.5,   # 화면 이동 위치 0 ~ 1
    "brightness": 0,          # -100 ~ 100
    "contrast": 1.0,          # 0.2 ~ 3.0
    "flip_h": False, "flip_v": False,
    "rotation": 0,            # 0 / 90 / 180 / 270
    "window_preset": "DICOM 기본값",   # "DICOM 기본값" / "자동" / "직접 입력"
    "wc": 128.0, "ww": 256.0,          # 현재 Window Center / Width
    "default_wc": 128.0, "default_ww": 256.0,   # DICOM 기본 Window 값
    "show_window_info": True,
}
```

## 시스템 사용자 유형

| 사용자 유형 | role 값 | 설명 |
|---|---|---|
| 관리자 | `admin` | 시스템 전체를 관리하는 사용자 |
| 검토자 | `reviewer` | 배정받은 영상을 판독하는 사용자 (의사) |
| 등록자 | `registrar` | DICOM 영상을 시스템에 올리는 사용자 (방사선사 등) |

### 관리자
- 모든 검사 목록 조회
- 사용자 역할 변경 (등록자 ↔ 검토자 ↔ 관리자)
- 검사의 검토 담당자 변경
- DICOM 등록, 주석·측정 저장, 판독문 작성 등 모든 기능 사용 가능

### 검토자
- 나에게 배정된 검사만 목록에 표시
- 영상 조작: 확대/축소, 화면 이동, 밝기·대비, Window, 대칭/회전
- 주석 추가, ai 폐렴 추론
- 판독문 작성 및 저장 (저장하면 상태가 `판독 완료`로 바뀜)

### 등록자
- 내가 등록한 검사만 목록에 표시
- DICOM 파일 업로드 및 메타데이터 확인
- 검사를 등록하면서 검토 담당자 배정
- 영상과 판독문 조회만 가능 (주석·판독문 수정 불가)

### 사용자 유형별 접근 가능 페이지

| 페이지 | 파일 | page 값 | 로그인 전 | 등록자 | 검토자 | 관리자 |
|---|---|---|:-:|:-:|:-:|:-:|
| 로그인 | `views/auth_login.py` | `login` | O | - | - | - |
| 회원가입 | `views/auth_signup.py` | `signup` | O | - | - | - |
| 영상 리스트 | `views/dicom_list.py` | `list` | X | O | O | O |
| 영상 상세 | `views/dicom_detail.py` | `detail` | X | O (조회만) | O | O |
| DICOM 등록 | `views/dicom_upload.py` | `upload` | X | O | X | O |
| 관리 | `views/admin.py` | `admin` | X | X | X | O |

- 로그인하지 않은 사용자는 `login`, `signup`만 볼 수 있습니다.
- 로그인한 사용자가 `login`, `signup`에 가면 `list`로 보냅니다.
- 권한이 없는 페이지에 들어가면 `list`로 보냅니다.
- 영상 상세는 관리자, 그 검사의 등록자(`registered_by`), 검토자(`reviewer`)만 볼 수 있습니다.

## DICOM 파일 경로
업로드 된 dcm 파일들은 경로만 db에 저장하고 실제 파일은 로컬의 /data/dicom 폴더에 저장합니다.  
**마찬가지로 dicom파일을 깃허브에 올리지 마세요!**

## 작업 방법
팀원별로 학번을 이름으로 해 branch를 생성한 다음 작업을 진행해 주세요.  
작업한 내용이 정상 동작함을 확인한 후 pull request를 사용해 main branch에 통합해 주세요.  

작업 과정에서 충돌 등의 문제가 발생하면 팀장에게 바로 알려주세요.

### 팀원별 역할 지침
- 팀원A: 팀장, firebase 관리, github 저장소 관리, ui 디자인 및 구현, 시스템 기능 및 동작 정의
- 팀원B: 폐렴 detection 모델 학습, 로그인 기능 구현, 관리 페이지 기능 구현 (admin.py, auth_login.py, auth_signup.py)
- 팀원c: dicom 업로드, 리스트, 뷰어 기능 구현(dicom_list.py, dicom_detail.py, dicom_upload.py)

각 파일 별로 아직 동작이 구현되지 않은 함수가 정의되어 있고 안에 어떤 동작을 구현해야하는지 적힌 TODO 주석이 있습니다.

함수의 내용만 구현하면 시스템이 동작되도록 만들어 놨으니 팀원분들은 자신에게 배정된 파일 속 함수들을 빠짐없이 구현해 주세요.

자신의 담당 외의 부분을 수정하면 충돌이 발생할 수 있습니다. UI변경이 필요할 때는 팀장에게 말해주세요.
