"""
창작 에셋 검수·패키징 도구 - 개선 후(after.py) 모듈.

[학습윤리 / 출처 및 직접 검증 기록]
- 참고 출처: Python 공식 문서 (abc, dataclasses, json, unittest 표준 라이브러리 문서)
- AI 활용 내역: Gemini를 활용해 Strategy 패턴 구조 분리, 입력 검증 및 예외 케이스를 검토함.
- 직접 검토·수정 내역:
  1) PackPolicy.allowed_kinds() 훅 메서드를 두어 mobile_demo의 허용 유형({"sprite", "text"})을 별도 분기 없이 처리하도록 수정함.
  2) bool이 int의 서브클래스인 점(isinstance(True, int) == True)을 고려해 용량 검증에서 bool을 제외함.
  3) 검증 실패 시 ReportWriter.write()를 호출하지 않도록 해 기존 저장 파일이 덮어써지지 않게 검증함.
  4) dict 입력(before.py / JSON 형식)도 AssetItem으로 변환·검증할 수 있도록 호환 로직을 보완함.
- 실행·검사 검증: `python -m unittest discover -s . -p "test_*.py" -v` 및 웹 앱 실행으로 동작 확인 완료.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
import json
from typing import Any


# [채택 제안 / 데이터 모델] before.py의 dict 구조를 타입 안전한 데이터클래스로 표현.
@dataclass
class AssetItem:
    asset_id: str
    name: str
    kind: str
    size_kb: int
    status: str = "ready"


REQUIRED_ASSET_KEYS = ("id", "name", "kind", "size_kb", "status")


# [직접 수정 / Strategy 인터페이스] 플랫폼별 단일·전체 용량 한도와 허용 에셋 종류를 정의.
# 참고: Python 공식 문서 - abc 모듈(ABC, abstractmethod)
class PackPolicy(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        pass

    @property
    @abstractmethod
    def max_single_kb(self) -> int:
        pass

    @property
    @abstractmethod
    def max_total_kb(self) -> int:
        pass

    # [직접 수정 / 훅 메서드] 전략별 허용 에셋 타입 제한을 위해 도입(미지정 시 None -> 전체 허용).
    def allowed_kinds(self) -> set[str] | None:
        return None


class WebPackPolicy(PackPolicy):
    @property
    def name(self) -> str:
        return "web"

    @property
    def max_single_kb(self) -> int:
        return 512

    @property
    def max_total_kb(self) -> int:
        return 2048


class DesktopPackPolicy(PackPolicy):
    @property
    def name(self) -> str:
        return "desktop"

    @property
    def max_single_kb(self) -> int:
        return 4096

    @property
    def max_total_kb(self) -> int:
        return 16384


# [직접 수정 / 작은 기능 변경] mobile_demo 전략 추가(단일 256KB, 전체 1024KB, sprite/text만 허용).
class MobileDemoPolicy(PackPolicy):
    @property
    def name(self) -> str:
        return "mobile_demo"

    @property
    def max_single_kb(self) -> int:
        return 256

    @property
    def max_total_kb(self) -> int:
        return 1024

    def allowed_kinds(self) -> set[str] | None:
        return {"sprite", "text"}


# [채택 제안 / 파일 입출력 분리] JSON 리포트 저장 및 조회 책임을 별도 클래스로 분리.
# 참고: Python 공식 문서 - json 모듈
class ReportWriter:
    def __init__(self, path: str = "after_report.json"):
        self.path = path

    def write(self, payload: dict) -> None:
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)

    def read(self) -> dict | None:
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            return None


# [직접 수정 / 입력 호환] dict 형태 에셋(before.py / JSON 입력)도 AssetItem으로 변환·검증.
def _coerce_asset_item(raw_item: Any) -> tuple[bool, str, AssetItem | None]:
    if isinstance(raw_item, AssetItem):
        return True, "", raw_item

    if isinstance(raw_item, dict):
        missing = [key for key in REQUIRED_ASSET_KEYS if key not in raw_item]
        if missing:
            return False, f"오류: 필수 키가 누락되었습니다 ({', '.join(missing)}).", None

        raw_size = raw_item["size_kb"]
        # [직접 검증 / bool 예외 처리] Python에서 bool은 int의 하위 클래스이므로 별도 배제함.
        if not isinstance(raw_size, (int, float)) or isinstance(raw_size, bool) or raw_size < 0:
            item_label = raw_item.get("name") or raw_item.get("id") or "항목"
            return False, f"오류: 잘못된 용량 값입니다 ({item_label}).", None

        return True, "", AssetItem(
            asset_id=str(raw_item["id"]),
            name=str(raw_item["name"]),
            kind=str(raw_item["kind"]),
            size_kb=raw_size,
            status=str(raw_item["status"]),
        )

    return False, f"오류: 지원하지 않는 에셋 형식입니다 ({type(raw_item).__name__}).", None


# [직접 수정 / 입력 검증] 빈 목록, 잘못된 용량, 필수 키 누락 등을 사전에 걸러냄.
def validate_assets(assets: list[AssetItem | dict[str, Any]]) -> tuple[bool, str]:
    if not isinstance(assets, list) or len(assets) == 0:
        return False, "오류: 에셋 목록이 비어 있습니다."
    for raw_item in assets:
        ok, err, item = _coerce_asset_item(raw_item)
        if not ok or item is None:
            return False, err
        if not isinstance(item.size_kb, (int, float)) or isinstance(item.size_kb, bool) or item.size_kb < 0:
            return False, f"오류: 잘못된 용량 값입니다 ({item.name})."
    return True, ""


# [직접 수정 / 서비스 조율] 정책 객체를 주입받아 검수·제외 사유 기록·리포트 저장을 수행함.
class PackagerService:
    def __init__(self, writer: ReportWriter, policies: dict[str, PackPolicy] | None = None):
        self.writer = writer
        self.policies = policies or {
            "web": WebPackPolicy(),
            "desktop": DesktopPackPolicy(),
            "mobile_demo": MobileDemoPolicy(),
        }

    def pack(self, assets: list[AssetItem | dict[str, Any]], target: str) -> tuple[bool, str, dict | None]:
        ok, err = validate_assets(assets)
        if not ok:
            # [직접 검증 / 저장 보호] 입력 검증 실패 시 writer.write()를 호출하지 않아 기존 파일을 보존함.
            return False, err, None

        normalized_assets: list[AssetItem] = []
        for raw_item in assets:
            conv_ok, conv_err, item = _coerce_asset_item(raw_item)
            if not conv_ok or item is None:
                return False, conv_err, None
            normalized_assets.append(item)

        policy = self.policies.get(target)
        if policy is None:
            return False, f"오류: 지원하지 않는 대상입니다 ({target}).", None
        allowed = policy.allowed_kinds()
        included: list[str] = []
        excluded: list[dict] = []
        total_kb = 0
        for item in normalized_assets:
            if item.status == "draft":
                excluded.append({"id": item.asset_id, "reason": "draft_status"})
                continue
            if allowed is not None and item.kind not in allowed:
                excluded.append({"id": item.asset_id, "reason": "unsupported_kind"})
                continue
            if item.size_kb > policy.max_single_kb:
                excluded.append({"id": item.asset_id, "reason": "exceeds_single_limit"})
                continue
            if total_kb + item.size_kb > policy.max_total_kb:
                excluded.append({"id": item.asset_id, "reason": "exceeds_total_limit"})
                continue
            included.append(item.asset_id)
            total_kb += item.size_kb
        result = {
            "target": policy.name,
            "included_ids": included,
            "excluded": excluded,
            "total_kb": total_kb,
            "within_total_limit": total_kb <= policy.max_total_kb,
        }
        self.writer.write(result)
        return True, f"완료: {len(included)}개 포함, {total_kb}KB", result