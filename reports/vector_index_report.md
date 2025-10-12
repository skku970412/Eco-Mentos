# 벡터 인덱스 검증 리포트

## 인덱스 빌드 요약
- 명령: `.venv/bin/python -m RAG.ingest --input RAG/data`
- 처리 결과
  - 문서 파싱 건수: 30,545
  - 추가된 청크: 30,545
  - 저장 경로: `data/index`
  - 임베딩: `sentence-transformers` 불가 → 자동으로 `tfidf` 백엔드(차원 4,096)로 폴백
  - 인덱스 스펙: `IVF4096,Flat` (훈련 경고 발생 시 자동으로 Flat로 전환)

## 구성 검증 (Synthetic)
1. **소규모(500개) → Flat 폴백 확인**  
   - 결과: `index_spec_effective = "Flat"`  
   - 해석: 학습 벡터가 부족하면 안전하게 Flat로 재구성.
2. **대규모(5,000개) + `IVF128,Flat`**  
   - 결과: `index_spec_effective = "IVF128,Flat"` 유지  
   - 해석: 충분한 학습 데이터에서 IVF가 정상 동작.
3. **대규모 + `HNSW32`**  
   - 결과: `index_spec_effective = "HNSW32"`  
   - 해석: HNSW 설정에도 문제 없이 검색 가능.

## 실제 데이터 질의 Top-5
쿼리는 `reports/vector_query_results.json`에 저장했으며, 상위 5개 청크의 출처/점수를 요약했다.

### Q1. 가계부실위험지수는 무엇인가?
| Rank | Score | Source | 요약 |
| ---- | ----- | ------ | ---- |
| 1 | 1.0235 | hangkookeconterms_jung.json | 경기동행지수 정의(=동행종합지수) |
| 2 | 0.8852 | maileconterms_jung.json | 로저스국제농산물지수 개요 및 CRB/FAO 지수 비교 |
| 3 | 0.8762 | maileconterms_jung.json | 동행종합지수 구성 지표 10종 |
| 4 | 0.8561 | maileconterms_jung.json | 보험의 순수위험 개념 설명 |
| 5 | 0.8556 | maileconterms_jung.json | 피셔지수 정의 및 산출 방식 |

### Q2. 인플레이션 정의
| Rank | Score | Source | 요약 |
| ---- | ----- | ------ | ---- |
| 1 | 1.5547 | maileconterms_jung.json | 재무전략 인플레이션(스톡→플로 전이) 설명 |
| 2 | 1.3643 | maileconterms_jung.json | 홈메이드 인플레이션(내수/코스트 요인) |
| 3 | 1.3242 | maileconterms_jung.json | 갤로핑 인플레이션 개념 및 영향 |
| 4 | 1.3091 | maileconterms_jung.json | 인플레이션 일반 정의와 화폐가치 하락 |
| 5 | 1.3020 | maileconterms_jung.json | 초과수요 인플레이션 원인과 사례 |

### Q3. 코스피 지수
| Rank | Score | Source | 요약 |
| ---- | ----- | ------ | ---- |
| 1 | 1.0930 | hangkookeconterms_jung.json | 코스피200 변동성지수(코스피 공포지수) |
| 2 | 1.0743 | hangkookeconterms_jung.json | 마일스톤 징크스(분기점 돌파 후 되밀림 현상) |
| 3 | 1.0468 | hangkookeconterms_jung.json | 위험성향지수(다중 시장 지표 기반) |
| 4 | 0.8806 | maileconterms_jung.json | 피셔지수 정의 및 지수 산출 방식 |
| 5 | 0.8745 | maileconterms_jung.json | S&P500 지수 개요 |

> 세 질문 모두 경제용어 사전형 데이터(`hangkookeconterms`, `maileconterms`)에서 상위 결과가 반환됐으며, Top-1이 질문과 직접 연관되는 항목은 아니지만 유사 경제 지표·지수 설명을 제공한다.

## 결론
- 인덱스 구성부터 실제 경제 용어 데이터 질의까지 정상 동작을 확인했다.
- 현재 `tfidf + IVF4096` 조합으로도 검색이 가능하지만, 정확한 매칭을 위해 추가적인 키워드/랭킹 튜닝이나 임베딩 모델(SentenceTransformer) 설치를 고려할 필요가 있다.
- 향후 리콜/지연 벤치마크를 통해 `VECTORSTORE_INDEX_SPEC`·`VECTORSTORE_NPROBE` 최적값을 도출하고, 필요시 SentenceTransformer 백엔드로 전환을 권장한다.
