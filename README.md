<h1><img src="front/public/favicon.svg" width="40" align="top" alt="축제어때 로고"> 축제어때</h1>

> 내 취향과 시기에 맞는 전국 지역축제를 추천하고, 다녀온 축제의 후기를 나누는 서비스

<br>

## 1. 프로젝트 기획서

- **프로젝트 명** : 축제어때 (지역축제 추천 서비스)
- **프로젝트 기간** : 2026년 12월 11일 ~ 2026년 12월 23일
- **프로젝트 인원** : 2명 (SSAFY 16기 「최종 애플리케이션 개발」 13회차)
- **프로젝트 소개** : 한국관광공사 TourAPI로 모은 전국 축제 888개를 한곳에서 보여 주고, 회원의 선호와 찜·후기 기록으로 다음에 갈 축제를 추천합니다. 축제 후기를 나누는 커뮤니티와, 문장으로 물으면 축제 추천·주변 정보·길찾기·여행 일정까지 알려 주는 AI 챗봇을 제공합니다.
- **프로젝트 목표** : 지역마다 흩어진 축제 정보를 한곳에 모으고, "이번 주말에 갈 만한 축제"를 내 취향에 맞게 바로 찾을 수 있는 서비스 제작
- **배포 주소** : 배포하지 않음 ([실행 방법](#7-실행-방법) 참고)
- **산출물** : 프로젝트 · 요구사항 · 기능 · DB · API 명세서 ([10. 프로젝트 산출물](#10-프로젝트-산출물) 참고)

### 1-1. 요구사항 구현 정도

| 번호   | 요구사항     | 구현 내용                                                                                              | 상태 |
| ------ | ------------ | ------------------------------------------------------------------------------------------------------ | ---- |
| F1301  | 축제 추천    | 선호 지역·테마 + 찜·후기 + 개최 시기 점수제 맞춤 추천, 비로그인 인기 추천, 비슷한 축제               | ✅   |
| F1302  | API 활용     | TourAPI(데이터 수집), 카카오맵(위치), 카카오 로컬·ODsay·TAGO(주변 정보·길찾기), GMS(챗봇)           | ✅   |
| F1303  | 커뮤니티     | 축제 후기·자유글 CRUD, 사진 최대 5장, 댓글·대댓글, 좋아요                                            | ✅   |
| F1304  | RESTful      | DRF API + Vue SPA, 자원 중심 URL, 알맞은 Method·Status Code                                           | ✅   |
| F1305  | 배포 (선택)  | -                                                                                                      | ❌   |
| NF1301 | Git 활용     | master / dev / feature 브랜치, 이슈 단위 MR, 커밋 컨벤션                                               | ✅   |
| NF1302 | API Key 관리 | `.env`는 올리지 않고 `.env.example`만 저장소에 포함, 키는 서버에서만 사용                          | ✅   |
| NF1303 | 축제 데이터  | 축제 888개 · 테마 태그 10개 fixture                                                                   | ✅   |
| NF1304 | 페이지       | 홈, 축제 찾기, 둘러보기(지도·달력), 상세, 찜, 커뮤니티 목록·상세·작성, 로그인·회원가입, 마이페이지 | ✅   |
| 심화   | 생성형 AI    | GMS(gpt-5.6-sol) AI 챗봇: 추천 · 주변 정보 · 길찾기 · 여행 일정                                     | ✅   |

<br>

## 2. 담당 기능

| 김동준 (조장 · Frontend)                           | 김동건 (Backend)                                        |
| --------------------------------------------------- | ------------------------------------------------------- |
| 디자인 시안 및 공통 UI 컴포넌트                     | Django 프로젝트 세팅                                    |
| Vue 개발 환경 · 카카오맵 키 설정                   | TourAPI 축제 수집 · 상세 정보 수집 · 정제 커맨드      |
| 공통 헤더 · 라우팅 · 스크롤 유지                  | 테마 태그 키워드 자동 분류, 지역 판정 규칙              |
| 회원가입 3단계 · 로그인 · 계정 찾기 화면          | 커스텀 User · 토큰 인증 회원 API                       |
| 인증 상태 관리 (Pinia, 401 처리)                    | 비밀번호 변경·찾기, 아이디 찾기, 탈퇴 API              |
| 회원가입 비밀번호 사전 검사 · 중복 확인 연동       | 중복 확인 · 비밀번호 사전 검사 API                     |
| 축제 검색 · 다중 필터 · 페이지네이션              | 축제 목록 · 상세 · 필터 API                           |
| 전국 축제 지도 · 카카오맵 마커 · 월별 달력        | 지역별 축제 수 · 지도 마커 API                         |
| 축제 상세 화면 · 요금 · 운영 정보 표시            | 축제 찜 API                                             |
| 찜 상태 연동 · 찜 목록                             | 점수제 맞춤 추천 · 인기 추천 · 비슷한 축제 API        |
| 홈 맞춤 추천 · 자동 슬라이드                       | 찜·후기 기반 추천 점수 조정                            |
| 커뮤니티 목록 · 상세 · 작성 · 정렬 · 답글       | 커뮤니티 게시글 · 사진 · 댓글 · 좋아요 API           |
| 마이페이지 정보 · 선호 수정 · 태그칩 · 계정 관리 | AI 챗봇 API (GMS)                                       |
| 챗봇 위젯 · 결과 카드 · 공유 메뉴                 | 축제 주변 정보 · 길찾기 (카카오 로컬 · ODsay · TAGO) |
| 챗봇 주변 정보 · 길찾기 · 일정 카드 화면          | 여행 일정 짜기 에이전트                                 |
| 메인 문구 · 탭 로고                                | 외부 API 파일 캐시 · 요청 제한, 시연 데이터(seed_demo) |

**공통** : 기획, 요구사항 · 기능 · DB · API 명세, 산출물 정리

### 2-1. 협업 방식

- **브랜치** : `master`(제출) ← `dev`(통합) ← `feature/기능명`(작업)
- **흐름** : GitLab 이슈 생성 → feature 브랜치 작업 → dev MR → 확인 후 master MR (`Closes #이슈번호`)
- **커밋 메시지** : `[#이슈번호]타입: 내용` (feat, fix, style, chore, docs, refactor)
- **문서** : [Notion](https://app.notion.com/p/433f48d4f5798044b265d7718812c99c)에 요구사항 · 기능 · DB · API 명세, 회의록, 간트차트 관리

<!-- TODO: 커밋 스크린샷 -->

<!-- ![커밋 기록](docs/readme/commits.png) -->

<br>

## 3. 기술 스택

| 구분     | 기술                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| -------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Language | ![Python](https://img.shields.io/badge/Python_3.11-3776AB?style=for-the-badge&logo=python&logoColor=white) ![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?style=for-the-badge&logo=javascript&logoColor=black) ![HTML5](https://img.shields.io/badge/HTML5-E34F26?style=for-the-badge&logo=html5&logoColor=white) ![CSS3](https://img.shields.io/badge/CSS3-1572B6?style=for-the-badge&logo=css&logoColor=white)                                                                                                                                                                                                                                                                                        |
| Backend  | ![Django](https://img.shields.io/badge/Django_5.2-092E20?style=for-the-badge&logo=django&logoColor=white) ![DRF](https://img.shields.io/badge/Django_REST_Framework-A30000?style=for-the-badge&logo=django&logoColor=white)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           |
| Frontend | ![Vue.js](https://img.shields.io/badge/Vue_3-4FC08D?style=for-the-badge&logo=vuedotjs&logoColor=white) ![Vue Router](https://img.shields.io/badge/Vue_Router-4FC08D?style=for-the-badge&logo=vuedotjs&logoColor=white) ![Pinia](https://img.shields.io/badge/Pinia-FFD859?style=for-the-badge&logoColor=black) ![Vite](https://img.shields.io/badge/Vite-646CFF?style=for-the-badge&logo=vite&logoColor=white) ![Axios](https://img.shields.io/badge/Axios-5A29E4?style=for-the-badge&logo=axios&logoColor=white) ![Bootstrap](https://img.shields.io/badge/Bootstrap_5.3-7952B3?style=for-the-badge&logo=bootstrap&logoColor=white)                                                                                  |
| Database | ![SQLite](https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 |
| 외부 API | ![TourAPI](https://img.shields.io/badge/TourAPI-0066B3?style=for-the-badge) ![Kakao Map · Local](https://img.shields.io/badge/Kakao_Map_·_Local-FFCD00?style=for-the-badge&logo=kakao&logoColor=black) ![ODsay](https://img.shields.io/badge/ODsay-00A0E9?style=for-the-badge) ![TAGO](https://img.shields.io/badge/TAGO_Bus-1E4FA0?style=for-the-badge) ![GMS](https://img.shields.io/badge/SSAFY_GMS_gpt--5.6--sol-412991?style=for-the-badge&logo=openai&logoColor=white)                                                                                                                                                                                                                                        |
| Tool     | ![Git](https://img.shields.io/badge/Git-F05032?style=for-the-badge&logo=git&logoColor=white) ![GitLab](https://img.shields.io/badge/GitLab-FC6D26?style=for-the-badge&logo=gitlab&logoColor=white) ![IntelliJ](https://img.shields.io/badge/IntelliJ_IDEA-000000?style=for-the-badge&logo=intellijidea&logoColor=white) ![VS Code](https://img.shields.io/badge/VS_Code-007ACC?style=for-the-badge) ![Postman](https://img.shields.io/badge/Postman-FF6C37?style=for-the-badge&logo=postman&logoColor=white) ![Figma](https://img.shields.io/badge/Figma-F24E1E?style=for-the-badge&logo=figma&logoColor=white) ![Notion](https://img.shields.io/badge/Notion-000000?style=for-the-badge&logo=notion&logoColor=white) |

### 3-1. 의존성 및 라이브러리

- **Backend** : `Django` `djangorestframework` `dj-rest-auth` `django-allauth` `django-cors-headers` `python-dotenv` `requests` `Pillow`
- **Frontend** : `vue` `vue-router` `pinia` `axios` `bootstrap` `vite` `@vitejs/plugin-vue` `Kakao Maps JavaScript SDK`

<br>

## 4. 시스템 아키텍처

프론트엔드 · 백엔드 · DB · 외부 API가 어떻게 연결되는지 나타낸 그림입니다.

![시스템 아키텍처](docs/readme/architecture.png)

- 프론트는 백엔드 API만 호출하고, 카카오 REST · ODsay · GMS 키는 **서버에서만** 사용합니다. (브라우저에는 카카오맵 JS 키만)
- 축제 데이터는 `collect_festivals` → `collect_details` → `refine_festivals` 커맨드로 TourAPI에서 모아 정리한 뒤 fixture(`festivals.json`)로 저장합니다.

<br>

## 5. ERD

![ERD](docs/readme/erd.png)

<br>

## 6. 구현 기능

> 각 항목을 누르면 설명과 화면 녹화가 펼쳐집니다.

### 6-1. 회원

<details>
<summary>회원가입</summary>

- 약관 동의 → 정보 입력 → 선호 지역 · 테마 선택(각 최대 3개) 3단계
- 아이디 · 닉네임 · 이메일은 서버 중복 확인 API(`GET /api/accounts/check/`)로 검사하고, 세 칸 모두 사용 가능이어야 다음 단계로 이동 (값을 바꾸면 다시 확인)
- 비밀번호 규칙(8자 이상, 문자로만 · 숫자로만 불가)은 다음 단계로 넘어가기 전에 `POST /api/accounts/check/password/`로 미리 검사
- 가입하면 바로 토큰을 발급하고, 약관 · 개인정보 동의 시각을 저장

![회원가입](docs/readme/signup.gif)

</details>

<details>
<summary>로그인 · 로그아웃 · 계정 찾기</summary>

- dj-rest-auth 토큰 인증: 로그인 시 받은 토큰을 Pinia · localStorage에 저장하고, axios 인터셉터가 모든 요청에 `Authorization: Token` 헤더를 붙임
- 토큰이 만료되거나 지워져 401이 오면 로그아웃 처리 후 로그인 화면으로 이동하고, 로그인하면 원래 보던 화면으로 복귀
- 아이디 찾기는 이름 · 이메일로 확인 후 일부를 가려서 표시 (`fest****_lover`)
- 비밀번호 찾기는 이름 · 아이디 · 이메일 확인 → 30분 안에 한 번만 쓸 수 있는 토큰으로 재설정
- 계정 찾기는 같은 IP에서 분당 10번으로 제한

**로그인**

![로그인](docs/readme/login.gif)

**로그아웃**

![로그아웃](docs/readme/logout.gif)

**계정 찾기 (아이디 찾기 · 비밀번호 재설정)**

![계정 찾기](docs/readme/find-account.gif)

</details>

<details>
<summary>마이페이지 · 회원 탈퇴</summary>

- 회원 정보 · 선호 지역 · 테마 수정, 프로필 사진(5MB 이하) 교체 · 삭제
- 찜한 축제, 내 후기 · 자유글 목록(태그칩으로 구분)
- 현재 비밀번호 확인 후 비밀번호 변경 (바꾼 뒤에도 로그인 유지)
- 탈퇴 시 내 글 · 사진 · 댓글 · 좋아요 삭제, 남의 답글이 달린 내 댓글은 "삭제된 댓글입니다"로 남겨 대화 유지

![마이페이지](docs/readme/mypage.gif)

</details>

### 6-2. 축제 · 추천

<details>
<summary>홈 추천 (인기 추천 · 맞춤 추천 점수제)</summary>

홈 맨 위에서 추천 축제 12개를 4개씩 자동 슬라이드합니다. 로그인 여부와 취향 정보에 따라 두 가지로 나뉩니다.

#### 비로그인 · 인기 추천 — "지금 인기 있는 축제"

- 비로그인이거나 선호 · 찜 · 후기가 하나도 없는 회원에게 표시
- 아직 끝나지 않았고 찜이 1개 이상인 축제를 **찜 많은 순**으로 (같으면 진행 중 · 곧 시작하는 순)
- 모자라면 **가까운 날짜 → 매년 이맘때** 축제로 채움
- 오른쪽 위 "로그인하고 맞춤 추천 받기"로 로그인 유도

![홈 인기 추천](docs/readme/home-popular.gif)

#### 로그인 · 맞춤 추천 — "내 취향에 맞는 축제"

- 선호 지역 · 테마나 찜 · 후기가 있는 회원에게 표시, 카드마다 **추천 이유 칩** 표시
- 아직 끝나지 않은 축제 중 이미 찜 · 후기한 축제를 빼고, 아래 점수를 합산해 **점수 높은 순 → 빨리 갈 수 있는 순**으로 정렬

| 항목 | 기준                             | 점수         |
| ---- | -------------------------------- | ------------ |
| 지역 | 내 선호 지역                     | **+3** |
|      | 찜 · 후기한 축제의 지역 (1개당) | +1 (최대 +2) |
| 테마 | 내 선호 테마                     | **+2** |
|      | 찜 · 후기한 축제의 테마 (1개당) | +1 (최대 +2) |
| 시기 | 진행 중 또는 7일 안에 시작       | +2           |
|      | 30일 안에 시작                   | +1           |
|      | 60일 넘게 하는 상설 행사         | −1          |

> 예) 선호 지역 부산 · 선호 테마 야경인 회원에게 부산에서 5일 뒤 시작하는 불꽃 축제(#야경)
> → 지역 +3, 테마 +2, 시기 +2 = **7점**

- 테마는 축제 태그 중 가장 잘 맞는 1개만 반영
- 선호가 중심이고 찜 · 후기는 **보조 점수** (상한을 둬서 찜을 많이 해도 선호를 넘지 않음)
- "내 찜·후기와 비슷해요"는 선호에 없는 지역 · 테마가 찜 · 후기로 맞았을 때만 표시
- 추천이 모자라면 **매년 이맘때 → 인기 → 가까운 날짜** 축제로 채움
- 아래 녹화: 선호 서울 · 부산 / 야경 · 음악·공연 → "취향 설정"에서 강원 / 겨울로 바꾸면 추천이 바로 바뀜

![홈 맞춤 추천](docs/readme/home-recommend.gif)

</details>

<details>
<summary>축제 찾기 (검색 · 필터)</summary>

- 키워드(이름 · 주소) · 지역 · 테마 · 진행 상태 · 월 · 요금(무료 · 일부 유료 · 유료) 필터를 함께 적용, 지역 · 테마는 여러 개 선택 가능
- 필터는 URL 쿼리에 담아 새로고침 · 뒤로 가기에도 유지, 페이지를 넘길 때만 목록 위치로 스크롤
- 요금은 TourAPI 상세 정보의 요금 원문을 `free · partial · paid · unknown`으로 분류해 저장

![축제 찾기](docs/readme/festival-search.gif)

</details>

<details>
<summary>축제 둘러보기 (지도 · 달력)</summary>

- 전국 지도에 시 · 도별 축제 수를 색으로 표시 (`GET /api/regions/stats/`)
- 시 · 도를 누르면 카카오맵에 그 지역 축제 마커 표시 (`GET /api/festivals/map/`, 좌표가 있는 축제만 페이지 없이 전부)
- 달력은 해당 월에 하루라도 진행되는 축제를 날짜별로 표시, 지역 필터 · 상시 행사 목록 제공

![축제 둘러보기](docs/readme/festival-explore.gif)

</details>

<details>
<summary>축제 상세 · 찜 · 비슷한 축제</summary>

- 기간 · 장소 · 운영 시간 · 요금 · 프로그램 · 문의처, 카카오맵 위치
- 하트 한 번으로 찜 · 찜 취소 (토글 API 하나, 응답에 찜 여부 · 찜 수 포함), 모든 목록 · 추천 응답에 내 찜 여부 표시
- 이 축제의 후기 목록 연결, 카카오톡 · 기기 공유 메뉴

**비슷한 축제 (최대 6개)**

지금 보는 축제의 지역 · 태그를 선호처럼 넣어 맞춤 추천과 같은 점수제로 계산합니다. 아직 끝나지 않은 축제 중 **지역이나 태그가 하나라도 겹치는 축제**만 후보가 됩니다.

| 항목 | 기준                                    | 점수         |
| ---- | --------------------------------------- | ------------ |
| 지역 | 같은 시 · 도                           | **+3** |
| 테마 | 태그가 겹침 (여러 개 겹쳐도 1개만 반영) | **+2** |
| 시기 | 진행 중 또는 7일 안에 시작              | +2           |
|      | 30일 안에 시작                          | +1           |
|      | 60일 넘게 하는 상설 행사                | −1          |

> 예) 해운대 빛축제(부산 · #야경 #겨울 …)를 볼 때
> → 온천천 빛축제(부산 · #야경 · 진행 중) = 3 + 2 + 2 = **7점**
> → 광안리 드론 라이트쇼(부산 · #야경 · 상설) = 3 + 2 + 2 − 1 = **6점**
> → 과학영재교육 페스티벌(서울 · #체험·가족 · 진행 중) = 2 + 2 = **4점**

- 점수 높은 순 → 빨리 갈 수 있는 순 → 기간이 짧은 순으로 정렬
- 지금 보는 축제와 같은 축제의 다른 해 · 회차는 제외 (이름에서 연도 · 회차를 떼고 비교)
- 6개가 안 되면 이미 끝났지만 이번 달 · 다음 달에 열렸던 축제(작년 이맘때) 중 겹치는 것으로 채움
- 보는 사람의 선호 · 찜과 무관하게 누구에게나 같은 목록

![축제 상세](docs/readme/festival-detail.gif)

</details>

### 6-3. 커뮤니티

<details>
<summary>게시글 작성 · 수정 · 삭제</summary>

- 축제 후기는 축제를 골라야 작성 가능 (DB의 축제 사진이 카드로 표시), 자유글은 축제 없이 작성
- 사진은 한 글에 최대 5장 · 장당 5MB, multipart로 올리고 수정 시 남길 사진 · 지울 사진을 함께 처리
- 수정 · 삭제는 작성자만 (다른 사람은 403)

![게시글 작성](docs/readme/community-write.gif)

</details>

<details>
<summary>목록 · 검색 · 정렬</summary>

- 분류(축제 후기 · 자유) · 축제 · 내 글 · 검색 필터
- 최신순 · 인기순(좋아요 많은 순) · 댓글순 정렬, 좋아요 · 댓글 수는 저장하지 않고 조회할 때 계산

![커뮤니티 목록](docs/readme/community-list.gif)

</details>

<details>
<summary>댓글 · 대댓글 · 좋아요</summary>

- 댓글 아래 한 단계 대댓글, 원댓글 바로 아래에서 답글 입력
- 답글이 달린 댓글을 지우면 "삭제된 댓글입니다"로 남기고, 마지막 답글까지 지워지면 함께 삭제
- 좋아요는 회원당 한 글에 한 번, 다시 누르면 취소 (M2M 토글)

![댓글 좋아요](docs/readme/community-comment.gif)

</details>

### 6-4. AI 챗봇 (생성형 AI)

화면 오른쪽 아래의 **챗봇 하나**에서 문장으로 물으면 질문 종류를 판단해 아래 세 기능 중 하나로 답합니다.

1. **축제 추천** : "이번 주말 부산 야경 축제 추천해줘"
2. **주변 정보 · 길찾기** : "해운대 빛축제 근처 맛집", "서울역에서 해운대 빛축제 가는 법"
3. **여행 일정 짜기** : "서울에서 부산 2박 3일 축제 여행 일정 짜줘"

LLM이 축제 정보를 **지어내지 않도록**, LLM에게는 "문장 해석"과 "설명 문장"만 맡기고 축제 · 장소 · 경로는 서버가 실제 데이터로 정합니다.

![챗봇 동작 흐름](docs/readme/chatbot-flow.png)

| LLM이 하는 일                       | 서버가 하는 일                                                                                              |
| ----------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| 질문에서 검색 조건 JSON 뽑기        | DB에서 축제 검색, 결과가 없으면 **작년 같은 시기 → 테마 → 키워드 → 요금 → 지역** 순으로 조건 완화 |
| 찾은 축제의 한 줄 설명 · 추천 이유 | 주변 정보(카카오 로컬), 길찾기(ODsay → 실패 시 TAGO · 카카오 지하철역)                                    |
| 일정의 하루 요약 문장               | 일정의 장소 · 시간대 · 이동 결정                                                                          |

- **LLM에 보내지 않는 것** : 회원 정보, 위치(가까운 순은 서버에서 거리 계산만), 이전 대화 원문(직전 답의 검색 조건만 이어 받음)
- **대화 보관** : 서버에 저장하지 않고 브라우저 탭(sessionStorage)에만 보관, 새로고침해도 대화와 열린 창이 그대로 남고, 탭을 닫거나 로그인 · 로그아웃하면 지워짐
- **크레딧 보호** : 비로그인 IP당 분당 5번, 회원 분당 15번 요청 제한
- **외부 API 보호** : 성공한 응답만 파일 캐시 1일, 3초가 넘으면 대기 문구

<details>
<summary>1. 축제 추천</summary>

- "이번 주말 부산 야경 축제 3개 추천해줘"처럼 문장으로 질문
- 기본 3개, 개수를 말하면 최대 6개, 정렬(기본 · 찜 많은 순 · 시작일 순 · 후기 많은 순 · 가까운 순) 지원
- 찜 · 후기 · 취향 기준 추천은 로그인 필요 (이미 찜 · 후기한 축제 제외)
- 카드는 접힌 상태, 누르면 자세히 보기 · 길찾기 · 공유
- "거기 근처 맛집은?", "2번 축제는?"처럼 앞서 보여 준 축제를 이어서 질문

![챗봇 추천](docs/readme/chatbot-recommend.gif)

</details>

<details>
<summary>2. 주변 정보 · 길찾기</summary>

- "해운대 빛축제 근처 음식점" → 카카오 로컬로 축제장 근처 지하철역 · 주차장 · 음식점 · 카페 · 숙소 · 관광명소를 가까운 순으로 안내
- "서울역에서 ○○축제 가는 방법" → ODsay로 걸리는 시간 · 요금 · 환승 횟수 · 구간 안내
- 다른 도시면 열차 · 고속버스 · 시외버스 · 항공 구간 후 **도착역에서 축제장까지** 이어서 조회
- ODsay를 못 쓰면 서울 · 부산 · 인천은 카카오 지하철역, 그 외는 TAGO 한 번에 가는 버스로 안내
- 키 없음 · 호출 실패 · 네트워크 오류를 원인별 문구로 안내

![챗봇 길찾기](docs/readme/chatbot-route.gif)

</details>

<details>
<summary>3. 여행 일정 짜기</summary>

- "서울에서 부산 2박 3일 축제 여행 일정 짜줘"
- 지역 · 기간 · 출발일이 빠지면 되묻고 예시 칩 제공, 답하면 앞 조건에 이어서 작성 (출발일은 그때 열리는 축제를 넣기 위해 필요)
- 서버가 실제 데이터로 하루하루 구성: 축제(DB) → 관광명소 · 음식점 · 숙소(카카오) → 이동(ODsay), 최대 7일
- 축제는 2일 이하 하루 1개, 3일 이상은 중간 날 하루 2개, 모자라면 관광명소로 채움
- 16시 이후 시작하는 축제는 저녁 식사 뒤에 배치, 점심 · 저녁은 같은 곳 반복 없음
- "하루 더 늘려 줘"로 이어서 수정

![챗봇 일정](docs/readme/chatbot-plan.gif)

</details>

<br>

## 7. 실행 방법

### 7-1. 환경 변수

`back/.env.example`, `front/.env.example`을 복사해 `.env`를 만들고 키를 채웁니다.

| 위치  | 변수                  | 용도                                                     |
| ----- | --------------------- | -------------------------------------------------------- |
| back  | `TOUR_API_KEY`      | TourAPI 데이터 수집 (fixture로 실행만 할 때는 없어도 됨) |
| back  | `GMS_KEY`           | AI 챗봇 (없으면 챗봇만 503)                              |
| back  | `KAKAO_REST_KEY`    | 챗봇 주변 정보 · 출발지 찾기                            |
| back  | `ODSAY_API_KEY`     | 챗봇 길찾기 (선택, 없으면 지하철 · TAGO 버스로 안내)    |
| front | `VITE_API_URL`      | 백엔드 주소 (기본 `http://127.0.0.1:8000/api`)         |
| front | `VITE_KAKAO_JS_KEY` | 카카오맵 JavaScript 키                                   |

### 7-2. Backend

```bash
cd back
python -m venv venv
source venv/Scripts/activate      # Windows Git Bash (macOS · Linux: source venv/bin/activate)
pip install -r requirements.txt
python manage.py migrate
python manage.py loaddata festivals   # 축제 888개 · 테마 태그 10개
python manage.py seed_demo            # (선택) 시연용 예시 회원 · 찜 · 후기
python manage.py runserver
```

### 7-3. Frontend

```bash
cd front
npm install
npm run dev
```

브라우저에서 `http://127.0.0.1:5173` 접속 (카카오 JavaScript SDK에 등록한 개발 주소라 `localhost`가 아닌 이 주소로 접속)

<br>

## 8. 트러블슈팅

### 8-1. "유료 축제 추천해줘"에 무료 축제가 섞이는 문제

- **원인** : 요금 조건이 `free: true` 하나뿐이라 유료 · 일부 유료를 구분할 수 없었음
- **해결** : TourAPI 상세 정보로 요금 원문을 수집해 `fee_type`(free · partial · paid · unknown)으로 분류하고, 챗봇 조건도 `fee` 세 가지로 나눔. 결과가 없을 때만 요금 조건을 풀도록 순서 조정

### 8-2. 버스 API(TAGO)만으로는 길찾기가 안 되는 문제

- **원인** : TAGO는 서울 · 부산 · 인천 버스를 제공하지 않고, 정류장 · 노선 조회만 있어 환승 · 소요 시간을 알 수 없음
- **해결** : ODsay 대중교통 길찾기를 주 경로로 쓰고, 서울 · 부산 · 인천은 카카오 지하철역, 나머지는 TAGO 한 번에 가는 버스로 대신 안내. 서울역 → 해운대처럼 **시외 경로**는 도착역(부산역)에서 축제장까지 경로를 한 번 더 이어서 조회

### 8-3. 외부 API 호출 제한과 느린 응답

- **문제** : 카카오 · ODsay는 하루 호출 수 제한이 있고, 길찾기는 몇 초씩 걸림
- **해결** : 성공한 응답만 파일 캐시(1일)에 저장해 같은 질문은 바로 응답. 3초가 넘으면 대기 문구를 띄우고, 실패는 "키 없음 / 호출 실패 / 네트워크 오류"로 원인별 안내

### 8-4. 찜을 많이 하면 선호 설정이 묻히는 추천

- **문제** : 찜 · 후기 점수 상한이 높아, 다른 지역 축제를 여러 개 찜하면 직접 고른 선호 지역보다 위로 올라옴
- **해결** : 찜 · 후기 점수 상한을 지역 +4 → +2, 테마 +3 → +2로 낮춰 선호(+3, +2)가 항상 중심이 되게 하고, 테스트로 순서 확인

### 8-5. 축제 데이터 정제 (지역 · 태그 오분류)

- **문제 1** : '전남광주통합특별시' 주소 때문에 광주 축제가 0건으로 집계됨 → 자치구(…구)면 광주, 시 · 군이면 전남으로 나누고 **주소 → 법정동 코드 → 지역코드** 순으로 판정
- **문제 2** : '불꽃'의 '꽃' 때문에 불꽃 축제가 #꽃·자연으로 분류됨 → 태그별 제외 단어를 두어 재분류 (145 → 134건)

### 8-6. 회원가입 중복 확인을 건너뛸 수 있는 문제

- **문제** : 중복 확인을 누르지 않아도 다음 단계로 넘어가, 마지막 가입 요청에서야 실패함
- **해결** : 중복 확인을 서버 API로 검사하고 세 칸 모두 "사용 가능"이어야 다음 단계로 이동. 가입 요청에서 중복으로 거절되면 해당 칸으로 되돌림

<br>

## 9. 보완할 점

- **배포** : AWS 등 배포는 진행하지 못함 (카카오 JS SDK 도메인 · 공유 링크 주소 설정 필요)
- **이메일 인증** : 비밀번호 찾기는 이름 · 아이디 · 이메일 확인으로만 처리, 실제 메일 인증은 추후 검토
- **모바일 화면** : 데스크톱 기준으로 구현, 모바일 레이아웃은 보완 필요
- **외부 API 의존** : TAGO · ODsay 키 승인 · IP 등록이 필요해 환경마다 길찾기 결과가 달라질 수 있음

### 9-1. 이후 고도화

<details>
<summary>계절별 메인 그림</summary>

- 메인 상단 그림이 계절마다 바뀜 (기상청 계절 구분 3개월, 날짜는 브라우저(PC) 시계 기준)
- 개발 서버(`npm run dev`)에서는 오른쪽 위 시연용 계절 버튼으로 바로 바꿔 볼 수 있음 (빌드에서는 빠짐)
- 그림은 WebP(140 ~ 200KB), 로그인 · 회원가입 그림과 축제 사진 대체 그림은 기존 그림 유지

**봄 (3 ~ 5월) · 벚꽃 길 나들이**

![봄 메인](docs/readme/season-spring.jpg)

**여름 (6 ~ 8월) · 바다 · 산**

![여름 메인](docs/readme/season-summer.jpg)

**가을 (9 ~ 11월) · 단풍 · 억새**

![가을 메인](docs/readme/season-autumn.jpg)

**겨울 (12 ~ 2월) · 눈**

![겨울 메인](docs/readme/season-winter.jpg)

</details>

<br>

## 10. 프로젝트 산출물

| 문서                                                     | 내용                                                                 |
| -------------------------------------------------------- | -------------------------------------------------------------------- |
| [프로젝트 명세서](docs/specs/프로젝트_명세서.pdf)         | 목표 · 개발 환경 · 기술 스택 · 작업 순서 · 간트차트 · 참고 자료 |
| [요구사항 명세서](docs/specs/요구사항_명세서.pdf)         | 기능 · 비기능 요구사항과 우선순위                                   |
| [기능 명세서](docs/specs/기능_명세서.pdf)                 | 회원 · 축제 · 커뮤니티 · 챗봇 기능별 상세                         |
| [데이터베이스 명세서](docs/specs/데이터베이스_명세서.pdf) | ERD와 테이블 · 컬럼 정의                                            |
| [API 명세서](docs/specs/API_명세서.pdf)                   | REST API 목록, 요청 · 응답 형식                                     |

<br>

## 11. 회고

### 김동준 (Frontend)

- Vue를 활용해 서비스 전반의 UI/UX를 설계하고 백엔드 API를 연동하며 프론트엔드 개발 역량을 키웠다. 특히 지도·달력 기반 탐색과 사용자 피드백을 반영한 화면 개선을 통해 사용자 중심 설계의 중요성을 배웠다.

<!-- TODO: 학습한 내용 · 어려웠던 부분 · 새로 배운 것 · 느낀 점 -->

### 김동건 (Backend)

- TourAPI로 모은 축제 데이터를 정제하고 Django REST Framework로 회원 · 축제 · 추천 · 커뮤니티 API와 점수제 추천을 만들었고, 길찾기는 카카오 로컬 · ODsay를 함께 쓰고 캐시를 붙여 호출 제한을 해결했습니다. 외부 API는 키 승인 · 호출 제한 · 실패 상황까지 고려해야 한다는 점과 이슈 단위 브랜치 · MR로 나누면 협업이 수월하다는 점을 배웠고, 배포와 모바일 화면을 마무리하지 못한 점은 아쉬워 다음에는 배포까지 고려해 일정을 잡고 싶습니다.
