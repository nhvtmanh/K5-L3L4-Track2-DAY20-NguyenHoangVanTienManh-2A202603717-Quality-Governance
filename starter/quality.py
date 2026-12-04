from lib.types import BatchAction, RuleResult, RuleSpec


def summarize_rule(rule: RuleSpec, eligible_count: int, bad_ids: list[str]) -> RuleResult:
    """Nhận đặc tả rule, số đơn vị đủ điều kiện và danh sách ID lỗi có thể lặp.
    Trả RuleResult có ID chuẩn hóa, tỷ lệ đạt, outcome, severity và action.
    Mẫu số 0 cho NO_DATA và tỷ lệ None. Báo lỗi nếu số ID lỗi phân biệt vượt mẫu số.
    Q01 có 2/3 đơn vị lỗi, tỷ lệ đạt là 1/3. Q06 có 1/20 đơn vị lỗi vẫn đạt 0,95.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch2 s9–s19 và Ch3 s20–s31.
    """
    unique_bad_ids = sorted(set(bad_ids))
    bad_count = len(unique_bad_ids)

    if eligible_count < 0:
        raise ValueError("eligible_count cannot be negative")

    if bad_count > eligible_count:
        raise ValueError("Bad count exceeds eligible count")

    if eligible_count == 0:
        pass_rate = None
        outcome = "NO_DATA"
        action = "WARN" if rule.severity == "WARN" else "HOLD"

    else:
        good_count = eligible_count - bad_count
        pass_rate = good_count / eligible_count

        passed = (
            good_count * 100
            >= rule.threshold * eligible_count
        )

        outcome = "PASS" if passed else "FAIL"
        action = "PASS" if passed else rule.action

    return RuleResult(
        rule_id=rule.rule_id,
        eligible_count=eligible_count,
        bad_ids=unique_bad_ids,
        pass_rate=pass_rate,
        outcome=outcome,
        severity=rule.severity,
        action=action,
    )


def decide_action(results: list[RuleResult]) -> BatchAction:
    """Nhận danh sách RuleResult của cùng lô.
    Trả BatchAction nghiêm trọng nhất theo thứ tự của rule.
    Danh sách rỗng trả PASS.
    Một kết quả WARN và một kết quả QUARANTINE cho action QUARANTINE.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch2 s9–s19 và Ch3 s20–s31.
    """
    priority: dict[BatchAction, int] = {
        "PASS": 0,
        "WARN": 1,
        "QUARANTINE": 2,
        "HOLD": 3,
    }

    selected_action: BatchAction = "PASS"

    for result in results:
        if priority[result.action] > priority[selected_action]:
            selected_action = result.action

    return selected_action
