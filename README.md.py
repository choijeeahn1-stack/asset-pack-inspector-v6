# Asset Pack Inspector

에셋 패키징 정책(`web`, `desktop`, `mobile_demo`)을 적용해 에셋 목록을 검증하고, 포함/제외 결과와 리포트(`after_report.json`)를 생성하는 도구입니다.

## 환경 요구사항
- Python 3.10 이상 (표준 라이브러리 `abc`, `dataclasses`, `json`, `unittest` 사용)

## 파일 구성
- `before.py`: 리팩터링 전 기준 코드
- `after.py`: Strategy 패턴(`PackPolicy`, `WebPackPolicy`, `DesktopPackPolicy`, `MobileDemoPolicy`) 및 `PackagerService`, `ReportWriter`가 적용된 코드
- `test_assets.py`: 단위 테스트 코드
- `web_app.py`: 웹 실행 인터페이스
- `sample_assets.json`: 샘플 에셋 데이터

## 실행 방법

### 1. 일반 실행 (Python 모듈/스크립트 실행)
프로젝트 폴더로 이동한 뒤, 아래 명령으로 `after.py`를 불러와 패키징을 실행할 수 있습니다.
```bash
python -c "from after import AssetItem, PackagerService, ReportWriter; assets = [AssetItem('A1', 'hero', 'sprite', 120, 'ready')]; svc = PackagerService(ReportWriter('after_report.json')); print(svc.pack(assets, 'mobile_demo'))"