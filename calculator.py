"""봉황 공방 • Python 3.9+ • standard library only."""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RECIPES = json.loads((ROOT / "recipes.json").read_text(encoding="utf-8"))
SUCCESS = (.90, .75, .65, .45, .30, .20, .10, .05, .02)
BREAK = (0, 0, 0, .05, .10, .15, .20, .25, .30)


def number(value, label, upper=10**16):
    if value is None or isinstance(value, bool) or value == "":
        raise ValueError(f"{label} 값을 입력하세요.")
    value = float(value)
    if not math.isfinite(value) or not 0 <= value <= upper:
        raise ValueError(f"{label} 범위를 확인하세요.")
    return value


def enhance(data):
    start, goal, protect = (int(data[k]) for k in ("start", "goal", "protect"))
    if not (0 <= start < goal <= 9 and 4 <= protect <= 10):
        raise ValueError("목표 단계는 현재 단계보다 높게 선택하세요.")
    token, scroll, weapon = [number(data[k], k) for k in ("token","scroll","weapon")]
    # Totals to reach i from +0. A break requires rebuilding i, then retrying.
    totals = [0.0] * 3
    baseline = totals.copy()
    rows = []
    survive = 1
    for i in range(goal):
        p = SUCCESS[i]
        protected = i+1 >= protect
        d = 0 if protected else (1-p)*BREAK[i]
        current = [i+1, int(protected), d]
        increment = [(c+d*t)/p for c,t in zip(current,totals)]
        totals = [t+v for t,v in zip(totals,increment)]
        if i+1 == start:
            baseline = totals.copy()
        if i >= start:
            survive *= p/(p+d)
            rows.append([i, p, d, *increment, sum(x*y for x,y in zip(increment,(token,scroll,weapon)))])
    counts = [t-b for t,b in zip(totals,baseline)]
    return dict(cost=sum(x*y for x,y in zip(counts,(token,scroll,weapon))), counts=counts,
                risk=1-survive, rows=rows)


def craft(data):
    idx = int(data["index"])
    if not 0 <= idx < len(RECIPES):
        raise ValueError("조합식을 확인하세요.")
    r = RECIPES[idx]
    p = number(data["rate"], "성공 확률", 100)/100
    if not p:
        raise ValueError("성공 확률은 0보다 커야 합니다.")
    values = data["prices"]
    def value(items):
        return sum(number(values.get(i["name"]), i["name"])*i["qty"] for i in items)
    cost = value(r["materials"])+number(data["fee"], "필요 금전")
    refund = number(data["refund"], "실패 회수액")
    sale = number(data["sale"], "판매가")
    proceeds = p*sale+(1-p)*refund
    return dict(cost=cost, profit=proceeds-cost, roi=(proceeds-cost)/cost if cost else None,
                breakeven=(cost-(1-p)*refund)/p,
                payoff=(sale-cost)/(cost-refund) if sale > cost > refund and p < 1 else None)


