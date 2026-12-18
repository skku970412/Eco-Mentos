# Eco-Mentos · 경제 지표 질의응답 데모

한 질문을 거시경제, 기업, 가계 관점으로 나눠 관련 문서를 검색하고 각 관점의 답변을 종합합니다. 모델을 준비하기 전에도 모의 AI 서버로 웹 화면과 요청 흐름을 확인할 수 있습니다.

## 1. 질문 한 건이 답변이 되기까지

예를 들어 “기준금리가 가계와 기업에 미치는 영향은?”이라는 질문에는 거시경제, 가계, 기업의 세 관점이 포함됩니다.

1. [질의 라우터](backend/src/routes/ask.ts)가 입력 `q`와 사용자가 선택한 관점에서 최대 세 역할을 고릅니다.
2. [검색 로직](backend/src/ai/rag.ts)은 역할별 자료를 모아 유사도 50%, 최신성 30%, 출처 신뢰도 20%로 순위를 정합니다. 현재 이 코드의 `queryNS`는 미리 정의된 샘플을 돌려줍니다.
3. [답변 조합 코드](backend/src/ai/bridge.ts)가 역할별 초안을 만들고 하나의 응답으로 정리합니다.

## 2. 실제 데이터와 모의 응답 구분

| 구성 요소 | 역할 |
| --- | --- |
| [질의 라우터](backend/src/routes/ask.ts) | 질문에서 관점을 선택하고 검색 결과와 초안을 결합합니다. |
| [모의 서버](scripts/mock_ai_server.py) | `/chat`과 `/rag/search`에 테스트 응답을 돌려줍니다. |
| [데모 차트](backend/src/routes/timeseries.ts) | `/timeseries`에 무작위로 생성한 90개 시점을 제공합니다. |
| [시장 데이터 API](market_api/app.py) | 외부 시계열을 조회하는 별도 FastAPI 서비스입니다. |
| [문서 검색](RAG/) | 문서 분할, 임베딩, 색인, 검색 코드를 담고 있습니다. |

## 3. 모의 서버로 웹 데모 실행

Python, Node.js, npm을 준비합니다. 첫 번째 터미널에서 저장소 루트를 기준으로 모의 서버를 시작합니다.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install fastapi uvicorn
python -m uvicorn scripts.mock_ai_server:app --port 8100
```

두 번째 터미널에서 `bash scripts/run_front_backend.sh`를 실행합니다. [통합 스크립트](scripts/run_front_backend.sh)가 웹과 API 의존성을 설치하고 두 개발 서버를 시작합니다. 기본 포트는 Next.js가 3000, Express가 3001입니다.

```sh
curl http://127.0.0.1:3001/health
curl -H 'Content-Type: application/json' -d '{"q":"기준금리가 가계와 기업에 미치는 영향은?"}' http://127.0.0.1:3001/ask
```

## 4. 연결 문제 확인

| 증상 | 확인 지점 |
| --- | --- |
| `POST /ask`가 400을 반환 | JSON 본문에 비어 있지 않은 `q`가 있는지 확인합니다. |
| 웹은 열리지만 답변이 오지 않음 | [모델 호출 코드](backend/src/ai/provider_local.ts)가 참조하는 `LOCAL_AI_BASE`와 모의 서버의 8100 포트를 대조합니다. |
| 시계열이 조회할 때마다 달라짐 | Express의 `/timeseries`는 모의 경로입니다. 시장 데이터 API의 `/series/{symbol}`과 구분합니다. |

[로컬 모델 코드](ai/main.py)를 연결할 때는 채팅 API와 문서 검색 경로를 따로 확인하세요. 채팅 주소만 바꿔도 검색 자료가 실제 문서로 자동 교체되지는 않습니다.

[프런트엔드](frontend/) · [백엔드](backend/) · [시장 데이터 설정](market_api/README.md) · [라이선스](LICENSE)
