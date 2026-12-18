# Eco-Mentos · 경제 지표 질의응답 데모

한 질문을 거시경제, 기업, 가계 관점으로 나눠 관련 문서를 검색하고 각 관점의 답변을 종합합니다. 모델을 준비하기 전에도 모의 AI 서버로 웹 화면과 요청 흐름을 확인할 수 있습니다.

## 먼저 데모 실행하기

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

## 실제 데이터와 데모 데이터 구분하기

| 구성 요소 | 역할 |
| --- | --- |
| [질의 라우터](backend/src/routes/ask.ts) | 질문에서 관점을 선택하고 검색 결과와 초안을 결합합니다. |
| [모의 서버](scripts/mock_ai_server.py) | `/chat`과 `/rag/search`에 테스트 응답을 돌려줍니다. |
| [데모 차트](backend/src/routes/timeseries.ts) | `/timeseries`에 무작위로 생성한 90개 시점을 제공합니다. |
| [시장 데이터 API](market_api/app.py) | 외부 시계열을 조회하는 별도 FastAPI 서비스입니다. |
| [문서 검색](RAG/) | 문서 분할, 임베딩, 색인, 검색 코드를 담고 있습니다. |

실제 AI 서버를 연결하려면 `LOCAL_AI_BASE`를 해당 서버로 바꾸고, 채팅과 검색 엔드포인트를 각각 확인하세요. [로컬 모델 코드](ai/main.py)는 채팅 경로를 제공합니다. 차트 수치를 해석하기 전에는 어느 데이터 경로가 연결돼 있는지도 확인해야 합니다.

[프런트엔드](frontend/) · [백엔드](backend/) · [시장 데이터 설정](market_api/README.md) · [라이선스](LICENSE)
