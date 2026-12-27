#!/usr/bin/env python3
"""Record an explicit human decision for an image-review proposal; never applies it."""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class ApprovalError(ValueError):
    pass


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def record_decision(
    package_path: Path,
    audit_path: Path,
    *,
    approver: str,
    decision: str,
    reason: str,
    reference: str = "",
) -> dict[str, Any]:
    approver = approver.strip()
    reason = reason.strip()
    reference = reference.strip()
    if not approver or len(approver) > 160:
        raise ApprovalError("approver is required (max 160 characters)")
    if decision not in {"approved", "rejected"}:
        raise ApprovalError("decision must be approved or rejected")
    if not reason or len(reason) > 2000:
        raise ApprovalError("reason is required (max 2,000 characters)")
    if len(reference) > 300:
        raise ApprovalError("reference must be 300 characters or fewer")
    try:
        package = json.loads(package_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ApprovalError(f"cannot read approval package: {exc}") from exc
    if not isinstance(package, dict) or package.get("format") != "majorfit-image-review-approval-v1":
        raise ApprovalError("unsupported approval package format")
    if package.get("repository") != "tobby5300-dev/koseu-app":
        raise ApprovalError("repository does not match target project")
    approval = package.get("approval")
    if not isinstance(approval, dict) or approval.get("status") != "pending_human_approval":
        raise ApprovalError("package is not pending human approval")
    changes = package.get("changes")
    if not isinstance(changes, list) or not changes or package.get("change_count") != len(changes):
        raise ApprovalError("package has no valid change list")
    digest = sha256(package_path)
    audit_path.parent.mkdir(parents=True, exist_ok=True)
    existing = []
    if audit_path.exists():
        for line_number, line in enumerate(audit_path.read_text(encoding="utf-8").splitlines(), start=1):
            if not line.strip():
                continue
            try:
                existing.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ApprovalError(f"audit log is malformed at line {line_number}") from exc
    if any(row.get("package_sha256") == digest for row in existing if isinstance(row, dict)):
        raise ApprovalError("a decision for this exact package has already been recorded")
    event = {
        "event": "image_review_approval_decision",
        "decision": decision,
        "approver": approver,
        "reason": reason,
        "reference": reference,
        "decided_at": datetime.now(timezone.utc).isoformat(),
        "package_file": package_path.name,
        "package_sha256": digest,
        "repository": package["repository"],
        "change_count": len(changes),
        "applied": False,
        "note": "Decision record only; catalogue changes require separate reviewed code commit.",
    }
    with audit_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, ensure_ascii=False) + "\n")
    return event


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("approval_package", type=Path)
    parser.add_argument("--audit-log", type=Path, required=True)
    parser.add_argument("--approver", required=True)
    parser.add_argument("--decision", choices=("approved", "rejected"), required=True)
    parser.add_argument("--reason", required=True)
    parser.add_argument("--reference", default="")
    args = parser.parse_args()
    try:
        event = record_decision(
            args.approval_package, args.audit_log,
            approver=args.approver, decision=args.decision,
            reason=args.reason, reference=args.reference,
        )
    except ApprovalError as exc:
        parser.error(str(exc))
    print(json.dumps({
        "decision": event["decision"],
        "approver": event["approver"],
        "decided_at": event["decided_at"],
        "package_sha256": event["package_sha256"],
        "change_count": event["change_count"],
        "applied": event["applied"],
        "audit_log": str(args.audit_log),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
