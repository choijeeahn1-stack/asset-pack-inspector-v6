import json
def run_package(assets, target="web"):
    if not isinstance(assets, list) or len(assets) == 0:
        return False, "오류: 에셋 목록이 비어 있습니다.", None
    for item in assets:
        for key in ("id", "name", "kind", "size_kb", "status"):
            if key not in item:
                return False, f"오류: 필수 항목({key})이 누락되었습니다.", None
        size = item["size_kb"]
        if not isinstance(size, (int, float)) or isinstance(size, bool) or size < 0:
            return False, f"오류: 잘못된 용량 값입니다 ({item['name']}).", None
    if target == "web":
        max_single = 512
        max_total = 2048
    elif target == "desktop":
        max_single = 4096
        max_total = 16384
    else:
        return False, f"오류: 지원하지 않는 대상입니다 ({target}).", None
    included = []
    excluded = []
    total_kb = 0
    for item in assets:
        if item["status"] == "draft":
            excluded.append({"id": item["id"], "reason": "draft_status"})
            continue
        if item["size_kb"] > max_single:
            excluded.append({"id": item["id"], "reason": "exceeds_single_limit"})
            continue
        if total_kb + item["size_kb"] > max_total:
            excluded.append({"id": item["id"], "reason": "exceeds_total_limit"})
            continue
        included.append(item["id"])
        total_kb += item["size_kb"]
    result = {
        "target": target,
        "included_ids": included,
        "excluded": excluded,
        "total_kb": total_kb,
        "within_total_limit": total_kb <= max_total,
    }
    return True, f"완료: {len(included)}개 포함, {total_kb}KB", result
def save_result(result, path="before_report.json"):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)