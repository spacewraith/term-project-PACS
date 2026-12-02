# term-project-PACS

## 실행방법(Windows 기준)
1. serviceAccountKey.json파일을 프로젝트 루트 디렉토리로 복사
2. .streamlit/secrets.toml.example를 복사해 .streamlit/secrets.toml 파일 생성후 web_api_key 복사
3. 터미널 상에서 프로젝트 폴더로 이동 후 다음과 같이 입력
```bash 
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
``` 

(에러가 발생할 경우 powershell의 정책 문제 때문일 가능성이 큽니다. 그럴 때는 아래와 같은 명령어를 입력해 주세요)

``` bash
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

**절대로 api키를 깃허브에 올리지 마세요!!**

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
- 판독문 작성 및 저장 (저장하면 상태가 `판독 완료`로 바뀜)

### 등록자
- 내가 등록한 검사만 목록에 표시
- DICOM 파일 업로드 및 메타데이터 확인
- 검사를 등록하면서 검토 담당자 배정
- 영상과 판독문 조회만 가능 (주석·판독문 수정 불가)

## DICOM 파일 경로
업로드 된 dcm 파일들은 로컬의 /data/dicom 폴더에 저장합니다.  
**마찬가지로 dicom파일을 깃허브에 올리지 마세요!**
