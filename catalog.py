"""조합 원본 데이터 편집."""
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from calculator import RECIPES, ROOT, number


def parse_items(text, icons):
    items = []
    seen = set()
    for row in text.splitlines():
        if not row.strip():
            continue
        parts = row.rsplit(",", 1)
        if len(parts) != 2:
            raise ValueError("재료는 한 줄에 '이름, 수량' 형식으로 입력하세요.")
        name, quantity = (part.strip() for part in parts)
        if not name or not quantity.isdecimal() or not 1 <= int(quantity) <= 10**9:
            raise ValueError("재료 이름과 1 이상의 정수 수량을 입력하세요.")
        if name in seen:
            raise ValueError(f"{name} 수량을 한 줄로 합쳐 주세요.")
        seen.add(name)
        items.append(dict(name=name, qty=int(quantity), icon=icons.get(name, "unlisted.png")))
    return items


def make_recipe(original, name, rate, fee, materials, returns):
    name = name.strip()
    if not name:
        raise ValueError("결과 아이템 이름을 입력하세요.")
    rate = rate.strip()
    probability = number(rate, "성공 확률", 100) if rate else None
    if probability == 0:
        raise ValueError("성공 확률은 0보다 크게 입력하거나 미확인일 때 비워 두세요.")
    fee = fee.strip() or "0"
    if not fee.isdecimal() or int(fee) > 10**16:
        raise ValueError("필요 금전은 0 이상의 정수로 입력하세요.")
    icons = {item["name"]: item["icon"] for r in RECIPES for item in [r, *r["materials"]]}
    ingredients = parse_items(materials, icons)
    if not ingredients:
        raise ValueError("필요 재료를 한 가지 이상 입력하세요.")
    failed = [dict(name=m["name"], qty=m["qty"]) for m in parse_items(returns, icons)]
    if original is None:
        variants = [r for r in RECIPES if r["name"] == name]
        original = dict(name=name, icon=icons.get(name, "unlisted.png"),
                        id=variants[0]["id"] if variants else max(r["id"] for r in RECIPES)+1,
                        variant=max((r["variant"] for r in variants), default=0)+1)
    return dict(original, rate=probability, fee=int(fee), materials=ingredients, fail=failed)


def persist_recipe(recipe, index):
    path = ROOT / "recipes.json"
    lock = path.with_suffix(".lock")
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError as exc:
        raise ValueError("도감을 저장 중입니다. 잠시 후 다시 시도하세요.") from exc
    os.close(fd)
    temporary = None
    try:
        if json.loads(path.read_text(encoding="utf-8")) != RECIPES:
            raise ValueError("다른 창에서 도감이 변경되었습니다. 프로그램을 다시 열어 주세요.")
        updated = RECIPES.copy()
        if index is None:
            index = len(updated)
            updated.append(recipe)
        else:
            updated[index] = recipe
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=ROOT, delete=False) as handle:
            temporary = Path(handle.name)
            json.dump(updated, handle, ensure_ascii=False, indent=1)
        temporary.replace(path)
        RECIPES[:] = updated
        return index
    finally:
        if temporary:
            temporary.unlink(missing_ok=True)
        lock.unlink(missing_ok=True)
