from typing import Literal

from lib.contracts import (contract_columns, contract_primary_key, enum, fixture_valid, logical_type,
                           migration_matches, valid_contract, version)
from lib.types import Approval, Change, CiResult, Contract, Migration, Ownership


def classify_changes(base: Contract, proposed: Contract) -> list[Change]:
    """Nhận hợp đồng ODCS base và candidate đã đọc.
    Trả danh sách Change có trường, dạng thay đổi và mức tương thích.
    Đổi tên được biểu diễn bằng hai thay đổi. Xét cả enum, khóa chính và mô tả.
    Đổi status thành order_status từ 1.4.0 lên 1.5.0 tạo 2 thay đổi phá tương thích.
    kind thuộc REMOVE, ADD, TYPE, REQUIRED, ENUM, DESCRIPTION, CLASSIFICATION, PRIMARY_KEY.
    classification là BREAKING hoặc COMPATIBLE theo docs/CONTRACT_RULES.md.
    Phần cột mất và cột thêm đã cấp sẵn. Cần bổ sung cột chung và khóa chính.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch4 s32–s44, Ch6 s59–s66 và s95.
    """
    old, new = contract_columns(base), contract_columns(proposed)
    changes = []
    for field in sorted(old.keys() - new.keys()):
        changes.append(Change(field, "REMOVE", "BREAKING", old[field]))
    for field in sorted(new.keys() - old.keys()):
        classification = "BREAKING" if new[field].get("required") else "COMPATIBLE"
        changes.append(Change(field, "ADD", classification, after=new[field]))
    # Cột chung: dùng logical_type, enum, required, description, classification.
    # Khóa chính: so contract_primary_key(base) với contract_primary_key(proposed).
    old = contract_columns(base)
    new = contract_columns(proposed)

    changes: list[Change] = []

    # 1. Removed columns
    for field in sorted(old.keys() - new.keys()):
        changes.append(
            Change(field, "REMOVE", "BREAKING", old[field])
        )

    # 2. Added columns
    for field in sorted(new.keys() - old.keys()):
        classification = (
            "BREAKING"
            if new[field].get("required")
            else "COMPATIBLE"
        )

        changes.append(
            Change(
                field,
                "ADD",
                classification,
                after=new[field],
            )
        )

    # 3. Common columns
    for field in sorted(old.keys() & new.keys()):
        before = old[field]
        after = new[field]

        # Logical type
        old_type = logical_type(before)
        new_type = logical_type(after)

        if old_type != new_type:
            classification = (
                "COMPATIBLE"
                if (old_type, new_type) == ("int", "bigint")
                else "BREAKING"
            )

            changes.append(
                Change(
                    field,
                    "TYPE",
                    classification,
                    old_type,
                    new_type,
                )
            )

        # Required / optional
        old_required = bool(before.get("required", False))
        new_required = bool(after.get("required", False))

        if old_required != new_required:
            classification = (
                "BREAKING"
                if new_required
                else "COMPATIBLE"
            )

            changes.append(
                Change(
                    field,
                    "REQUIRED",
                    classification,
                    old_required,
                    new_required,
                )
            )

        # Enum domain
        old_enum = enum(before)
        new_enum = enum(after)

        old_domain = (
            None if old_enum is None else set(old_enum)
        )
        new_domain = (
            None if new_enum is None else set(new_enum)
        )

        if old_domain != new_domain:
            if new_domain is None:
                classification = "COMPATIBLE"
            elif old_domain is None:
                classification = "BREAKING"
            elif old_domain <= new_domain:
                classification = "COMPATIBLE"
            else:
                classification = "BREAKING"

            changes.append(
                Change(
                    field,
                    "ENUM",
                    classification,
                    old_enum,
                    new_enum,
                )
            )

        # Description
        old_description = before.get("description")
        new_description = after.get("description")

        if old_description != new_description:
            changes.append(
                Change(
                    field,
                    "DESCRIPTION",
                    "COMPATIBLE",
                    old_description,
                    new_description,
                )
            )

        # Data classification
        old_classification = before.get("classification")
        new_classification = after.get("classification")

        if old_classification != new_classification:
            changes.append(
                Change(
                    field,
                    "CLASSIFICATION",
                    "COMPATIBLE",
                    old_classification,
                    new_classification,
                )
            )

    # 4. Primary key
    old_pk = contract_primary_key(base)
    new_pk = contract_primary_key(proposed)

    if old_pk != new_pk:
        changes.append(
            Change(
                "primary_key",
                "PRIMARY_KEY",
                "BREAKING",
                old_pk,
                new_pk,
            )
        )

    return changes


def required_bump(changes: list[Change]) -> Literal["major", "minor", "patch"]:
    """Nhận danh sách Change từ phép so hợp đồng.
    Trả major, minor hoặc patch tối thiểu theo thay đổi nghiêm trọng nhất.
    Danh sách rỗng có mức tối thiểu patch.
    Thêm 1 cột optional và sửa 1 mô tả yêu cầu minor, ví dụ 1.4.0 lên 1.5.0.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch4 s32–s44, Ch6 s59–s66 và s95.
    """
    if any(
        change.classification == "BREAKING"
        for change in changes
    ):
        return "major"

    if any(
        change.kind != "DESCRIPTION"
        for change in changes
    ):
        return "minor"

    return "patch"


def contract_gate(base: Contract, proposed: Contract, migration: Migration | None,
                  trusted_approvals: list[Approval], ownership: Ownership,
                  rows: list[dict[str, object]]) -> CiResult:
    """Nhận base, candidate, migration tùy chọn, registry phê duyệt tin cậy, ownership và các hàng fixture.
    Trả CiResult(decision, reason, fixture_check, changes). decision là PASS hoặc BLOCK.
    reason theo bảng "Thứ tự quyết định" trong docs/CONTRACT_RULES.md. Hai reason khi PASS là
    COMPATIBLE_CHANGE (không tăng major) và MIGRATION_VERIFIED (tăng major).
    fixture_check là SKIPPED khi chưa chạy fixture, PASS hoặc FAIL khi đã chạy.
    version(contract) trả bộ số (major, minor, patch). migration_matches và fixture_valid
    được cấp sẵn trong lib/contracts.py.
    Kiểm hình dạng và phiên bản trước khi kiểm phê duyệt, migration và fixture. Fixture rỗng không xác nhận migration.
    Đổi cột ở 1.5.0 bị BLOCK. Candidate 2.0.0 cần đủ phê duyệt khớp digest và fixture đạt.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch4 s32–s44, Ch6 s59–s66 và s95.
    """
    # 1. Validate contract structure and identity
    base_document = base.document
    proposed_document = proposed.document

    if (
        not isinstance(base_document, dict)
        or not isinstance(proposed_document, dict)
        or not valid_contract(base)
        or not valid_contract(proposed)
        or base_document["id"] != proposed_document["id"]
    ):
        return CiResult(
            "BLOCK",
            "INVALID_CONTRACT",
        )

    changes = classify_changes(base, proposed)
    bump = required_bump(changes)

    old_version = version(base)
    new_version = version(proposed)

    major_increased = new_version[0] > old_version[0]

    # 2. Breaking changes require a major bump
    if bump == "major" and not major_increased:
        return CiResult(
            "BLOCK",
            "BREAKING_REQUIRES_MAJOR",
            changes=changes,
        )

    # 3. Validate minimum version bump
    if (
        new_version <= old_version
        or (
            bump == "minor"
            and not major_increased
            and new_version[1] <= old_version[1]
        )
    ):
        return CiResult(
            "BLOCK",
            "VERSION_BUMP_TOO_SMALL",
            changes=changes,
        )

    # 4. Major changes require trusted consumer approvals
    if major_increased:
        target_version = proposed_document["version"]

        approved_consumers = {
            approval.consumer_id
            for approval in trusted_approvals
            if approval.to_version == target_version
            and approval.candidate_sha256 == proposed.sha256
        }

        if not (
            ownership.required_consumers
            <= approved_consumers
        ):
            return CiResult(
                "BLOCK",
                "MISSING_CONSUMER_APPROVAL",
                changes=changes,
            )

        # 5. Validate migration
        if not migration_matches(
            base, proposed, migration
        ):
            return CiResult(
                "BLOCK",
                "MIGRATION_MISMATCH",
                changes=changes,
            )

    # 6. Validate fixture
    active_migration = migration if major_increased else None

    if not fixture_valid(
        proposed,
        rows,
        active_migration,
    ):
        return CiResult(
            "BLOCK",
            "FIXTURE_FAILED",
            fixture_check="FAIL",
            changes=changes,
        )

    # 7. All conditions passed
    return CiResult(
        decision="PASS",
        reason=(
            "MIGRATION_VERIFIED"
            if major_increased
            else "COMPATIBLE_CHANGE"
        ),
        fixture_check="PASS",
        changes=changes,
    )
