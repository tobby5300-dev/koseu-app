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
    manifest_path: Path | None = None,
    expected_package_sha256: str = "",
    expected_manifest_sha256: str = "",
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
    if expected_package_sha256 and digest.lower() != expected_package_sha256.strip().lower():
        raise ApprovalError("package SHA-256 does not match the expected snapshot")
    manifest_digest = ""
    if manifest_path is not None:
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ApprovalError(f"cannot read patch manifest: {exc}") from exc
        if not isinstance(manifest, dict) or manifest.get("format") != "majorfit-image-review-patch-preview-v1":
            raise ApprovalError("unsupported patch manifest format")
        if manifest.get("status") != "prepared_for_human_review_not_applied":
            raise ApprovalError("patch manifest is not in review-only state")
        if manifest.get("total_change_count") != len(changes):
            raise ApprovalError("manifest change count does not match approval package")
        manifest_digest = sha256(manifest_path)
        if expected_manifest_sha256 and manifest_digest.lower() != expected_manifest_sha256.strip().lower():
            raise ApprovalError("manifest SHA-256 does not match the expected snapshot")
    elif expected_manifest_sha256:
        raise ApprovalError("manifest path is required when an expected manifest SHA-256 is supplied")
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
        "manifest_file": manifest_path.name if manifest_path is not None else "",
        "manifest_sha256": manifest_digest,
        "repository": package["repository"],
        "change_count": len(changes),
        "applied": False,
        "note": "Decision record only; catalogue changes require separate reviewed code commit.",
    }
    with audit_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, ensure_ascii=False) + "\n")
    return event


def verify_audit(
    package_path: Path,
    audit_path: Path,
    *,
    manifest_path: Path | None = None,
) -> dict[str, Any]:
    """Verify the latest decision for these exact inputs; does not authenticate its author."""
    if not package_path.is_file() or not audit_path.is_file():
        raise ApprovalError("package and audit log must both exist")
    package_digest = sha256(package_path)
    manifest_digest = sha256(manifest_path) if manifest_path is not None else ""
    matches = []
    for line_number, line in enumerate(audit_path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ApprovalError(f"audit log is malformed at line {line_number}") from exc
        if not isinstance(event, dict):
            raise ApprovalError(f"audit entry at line {line_number} is not an object")
        if event.get("package_sha256") == package_digest:
            matches.append(event)
    if len(matches) != 1:
        raise ApprovalError(f"expected exactly one decision for this package, found {len(matches)}")
    event = matches[0]
    if event.get("event") != "image_review_approval_decision":
        raise ApprovalError("unexpected audit event type")
    if event.get("decision") not in {"approved", "rejected"}:
        raise ApprovalError("invalid recorded decision")
    if not isinstance(event.get("approver"), str) or not event["approver"].strip():
        raise ApprovalError("recorded approver is missing")
    if not isinstance(event.get("reason"), str) or not event["reason"].strip():
        raise ApprovalError("recorded reason is missing")
    if event.get("repository") != "tobby5300-dev/koseu-app":
        raise ApprovalError("audit repository does not match target project")
    if event.get("applied") is not False:
        raise ApprovalError("approval audit must not claim catalogue changes were applied")
    try:
        decided_at = datetime.fromisoformat(str(event.get("decided_at", "")).replace("Z", "+00:00"))
    except ValueError as exc:
        raise ApprovalError("recorded decision timestamp is invalid") from exc
    if decided_at.tzinfo is None or decided_at.utcoffset() is None:
        raise ApprovalError("recorded decision timestamp must include a timezone")
    if manifest_path is not None and event.get("manifest_sha256") != manifest_digest:
        raise ApprovalError("manifest SHA-256 does not match the recorded decision")
    if manifest_path is None and event.get("manifest_sha256"):
        raise ApprovalError("manifest path is required to verify this decision")
    return {
        "status": "audit_record_verified",
        "decision": event["decision"],
        "approver": event["approver"],
        "package_sha256": package_digest,
        "manifest_sha256": manifest_digest,
        "authenticated_identity": False,
        "tamper_proof": False,
        "applied": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("approval_package", type=Path)
    parser.add_argument("--audit-log", type=Path, required=True)
    parser.add_argument("--approver", required=True)
    parser.add_argument("--decision", choices=("approved", "rejected"), required=True)
    parser.add_argument("--reason", required=True)
    parser.add_argument("--reference", default="")
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--expected-package-sha256", default="")
    parser.add_argument("--expected-manifest-sha256", default="")
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    try:
        if args.verify_only:
            result = verify_audit(args.approval_package, args.audit_log, manifest_path=args.manifest)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        event = record_decision(
            args.approval_package, args.audit_log,
            approver=args.approver, decision=args.decision,
            reason=args.reason, reference=args.reference,
            manifest_path=args.manifest,
            expected_package_sha256=args.expected_package_sha256,
            expected_manifest_sha256=args.expected_manifest_sha256,
        )
    except ApprovalError as exc:
        parser.error(str(exc))
    print(json.dumps({
        "decision": event["decision"],
        "approver": event["approver"],
        "decided_at": event["decided_at"],
        "package_sha256": event["package_sha256"],
        "manifest_sha256": event["manifest_sha256"],
        "change_count": event["change_count"],
        "applied": event["applied"],
        "audit_log": str(args.audit_log),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
