#!/usr/bin/env python3
"""Verify and optionally restore catalogues from an image-review patch backup."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

CATALOGUES = {"products.json", "products-ably.json", "products-temuali.json"}
MANIFEST_FORMAT = "majorfit-image-review-patch-preview-v1"


class RollbackError(ValueError):
    pass


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def contained_path(root: Path, relative: str) -> Path:
    candidate = (root / relative).resolve()
    try:
        candidate.relative_to(root.resolve())
    except ValueError as exc:
        raise RollbackError(f"path escapes rollback package: {relative}") from exc
    return candidate


def rollback(manifest_path: Path, catalogue_dir: Path, apply: bool = False) -> dict[str, Any]:
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RollbackError(f"cannot read manifest: {exc}") from exc
    if not isinstance(manifest, dict) or manifest.get("format") != MANIFEST_FORMAT:
        raise RollbackError("unsupported patch manifest format")
    if manifest.get("status") != "prepared_for_human_review_not_applied":
        raise RollbackError("manifest is not a prepared preview")
    files = manifest.get("files")
    if not isinstance(files, list) or not files:
        raise RollbackError("manifest has no file records")

    package_root = manifest_path.parent.resolve()
    plans = []
    seen: set[str] = set()
    for item in files:
        if not isinstance(item, dict):
            raise RollbackError("invalid file record")
        filename = item.get("catalogue")
        if filename not in CATALOGUES or filename in seen:
            raise RollbackError(f"invalid or duplicate catalogue name: {filename}")
        seen.add(filename)
        source = catalogue_dir / filename
        backup = contained_path(package_root, str(item.get("backup") or ""))
        proposed = contained_path(package_root, str(item.get("proposed") or ""))
        if not source.is_file() or not backup.is_file() or not proposed.is_file():
            raise RollbackError(f"missing source, backup, or proposed file for {filename}")
        expected_current = str(item.get("proposed_sha256") or "")
        expected_backup = str(item.get("source_sha256") or "")
        if not expected_current or not expected_backup:
            raise RollbackError(f"missing SHA-256 guard for {filename}")
        actual_current = sha256(source)
        actual_backup = sha256(backup)
        if actual_current != expected_current:
            raise RollbackError(
                f"refusing rollback for {filename}: current SHA-256 does not match proposed preview"
            )
        if actual_backup != expected_backup:
            raise RollbackError(f"backup integrity check failed for {filename}")
        plans.append({
            "catalogue": filename,
            "source": source,
            "backup": backup,
            "current_sha256": actual_current,
            "restored_sha256": actual_backup,
        })

    action = "rollback_applied" if apply else "rollback_preflight_passed"
    audit_path = package_root / "rollback-audit.jsonl"
    event = {
        "event": action,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "manifest": manifest_path.name,
        "files": [{
            "catalogue": item["catalogue"],
            "before_sha256": item["current_sha256"],
            "restored_sha256": item["restored_sha256"],
        } for item in plans],
    }
    if apply:
        # All files are checked before the first write. Each replacement is atomic.
        for item in plans:
            fd, temporary_name = tempfile.mkstemp(
                prefix=item["catalogue"] + ".", suffix=".rollback", dir=item["source"].parent
            )
            os.close(fd)
            temporary = Path(temporary_name)
            try:
                shutil.copyfile(item["backup"], temporary)
                os.replace(temporary, item["source"])
            finally:
                temporary.unlink(missing_ok=True)
        event["verified_after_restore"] = all(
            sha256(item["source"]) == item["restored_sha256"] for item in plans
        )
        if not event["verified_after_restore"]:
            event["event"] = "rollback_verification_failed"
            with audit_path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(event, ensure_ascii=False) + "\n")
            raise RollbackError("post-restore hash verification failed; inspect audit log")
    with audit_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, ensure_ascii=False) + "\n")
    return {
        "status": action,
        "applied": apply,
        "file_count": len(plans),
        "audit_log": str(audit_path),
        "files": event["files"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--catalog-dir", type=Path, required=True)
    parser.add_argument(
        "--apply", action="store_true",
        help="perform restoration; without this flag only validates rollback readiness",
    )
    args = parser.parse_args()
    try:
        result = rollback(args.manifest, args.catalog_dir, apply=args.apply)
    except RollbackError as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
