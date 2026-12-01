# KBO 경기 결과 출처 및 이용 조건

- 출처는 [한국어 위키백과의 2026년 한국시리즈 문서](https://ko.wikipedia.org/wiki/2026%EB%85%84_%ED%95%9C%EA%B5%AD%EC%8B%9C%EB%A6%AC%EC%A6%88)입니다. ‘경기 기록’ 요약 표에서 1~5차전 결과를 추출하고 점수로 승리 팀을 계산했습니다.
- 수집 데이터의 라이선스는 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.ko)입니다. 재배포 시 출처와 라이선스 링크를 표시하고 변경 사항을 밝히며, 개작물에는 동일한 라이선스를 적용합니다.
- 2026년 12월 1일 확인한 [robots.txt](https://ko.wikipedia.org/robots.txt)의 일반 수집기 규칙에서 지정 문서 경로는 허용 범위였습니다. `/w/` 및 `/api/`에는 제한이 있으며, 해당 API는 호출하지 않습니다.
- 저장소 주소가 든 User-Agent로 쿼리 문자열 없이 문서 HTML을 요청합니다. 응답은 `.cache/`에 보관하여 재실행에서 재사용합니다. 403이면 즉시 중단하며, 429는 유효한 Retry-After가 있을 때 그 시간만큼 기다린 뒤 한 번 재시도합니다.
