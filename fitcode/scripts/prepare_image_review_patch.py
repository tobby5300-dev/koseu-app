#!/usr/bin/env python3
"""Prepare a human-review-only image status patch; never edits source catalogues."""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import shutil
from collections import defaultdict
from pathlib import Path
from typing import Any

CATALOGUES = (
    "products.json",
    "products-ably.json",
    "products-temuali.json",
)
FORMAT = "majorfit-image-review-approval-v1"
STATUSES = {"matched", "mismatch", "unclear"}


class PackageError(ValueError):
    pass


def load_catalogue(path: Path) -> tuple[Any, list[dict[str, Any]]]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PackageError(f"cannot read catalogue {path.name}: {exc}") from exc
    if isinstance(payload, list):
        rows = payload
    elif isinstance(payload, dict) and isinstance(payload.get("products"), list):
        rows = payload["products"]
    else:
        raise PackageError(f"unsupported catalogue structure: {path.name}")
    if not all(isinstance(row, dict) and row.get("id") for row in rows):
        raise PackageError(f"invalid product row or missing id: {path.name}")
    return payload, rows


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def prepare(package_path: Path, catalogue_dir: Path, output_dir: Path) -> dict[str, Any]:
    try:
        package = json.loads(package_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PackageError(f"cannot read approval package: {exc}") from exc
    if not isinstance(package, dict) or package.get("format") != FORMAT:
        raise PackageError("unsupported approval package format")
    approval = package.get("approval")
    if not isinstance(approval, dict) or approval.get("status") != "pending_human_approval":
        raise PackageError("package is not in pending_human_approval state")
    if approval.get("rollback_required") is not True:
        raise PackageError("rollback_required must be true")
    if package.get("repository") != "tobby5300-dev/koseu-app":
        raise PackageError("repository does not match the target project")
    changes = package.get("changes")
    if not isinstance(changes, list) or package.get("change_count") != len(changes):
        raise PackageError("change_count does not match changes array")
    if len(changes) > 5000:
        raise PackageError("more than 5,000 changes are not allowed")

    catalogues: dict[str, tuple[Any, list[dict[str, Any]]]] = {}
    occurrences: dict[str, list[tuple[str, dict[str, Any]]]] = defaultdict(list)
    for filename in CATALOGUES:
        path = catalogue_dir / filename
        payload, rows = load_catalogue(path)
        catalogues[filename] = (payload, rows)
        seen: set[str] = set()
        for row in rows:
            product_id = str(row["id"])
            if product_id in seen:
                raise PackageError(f"duplicate product id {product_id} inside {filename}")
            seen.add(product_id)
            occurrences[product_id].append((filename, row))

    seen_package_ids: set[str] = set()
    staged: dict[str, list[dict[str, Any]]] = {name: [] for name in CATALOGUES}
    for index, change in enumerate(changes, start=1):
        label = f"change {index}"
        if not isinstance(change, dict):
            raise PackageError(f"{label} must be an object")
        product_id = str(change.get("product_id") or "")
        if not product_id or product_id in seen_package_ids:
            raise PackageError(f"{label} has missing or duplicate product_id")
        seen_package_ids.add(product_id)
        if change.get("operation") != "manual_review_required":
            raise PackageError(f"{label} has an unsupported operation")
        proposed = str(change.get("proposed_image_match_status") or "").lower()
        current = str(change.get("current_image_match_status") or "").lower()
        if proposed not in STATUSES or not current or proposed == current:
            raise PackageError(f"{label} has invalid current/proposed status")
        matches = occurrences.get(product_id, [])
        if len(matches) != 1:
            reason = "not found" if not matches else "ambiguous across catalogues"
            raise PackageError(f"{label} product_id {product_id} is {reason}")
        filename, row = matches[0]
        expected = {
            "product_name": str(row.get("name") or ""),
            "seller": str(row.get("site") or ""),
            "gender": str(row.get("gender") or ""),
            "product_url": str(row.get("url") or ""),
        }
        for field, actual in expected.items():
            if str(change.get(field) or "") != actual:
                raise PackageError(f"{label} metadata mismatch for {product_id}: {field}")
        actual_status = str(row.get("image_match_status") or row.get("imageMatchStatus") or "unverified").lower()
        if actual_status != current:
            raise PackageError(f"{label} stale status for {product_id}: expected {current}, found {actual_status}")
        staged[filename].append({
            "product_id": product_id,
            "product_name": expected["product_name"],
            "before": actual_status,
            "after": proposed,
        })

    if not changes:
        raise PackageError("there are no changes to prepare")

    backup_dir = output_dir / "backups"
    preview_dir = output_dir / "preview"
    diff_dir = output_dir / "diffs"
    for directory in (backup_dir, preview_dir, diff_dir):
        directory.mkdir(parents=True, exist_ok=True)

    file_manifest = []
    for filename in CATALOGUES:
        source = catalogue_dir / filename
        payload, rows = catalogues[filename]
        edits = staged[filename]
        if not edits:
            continue
        backup_path = backup_dir / filename
        proposed_path = preview_dir / filename
        diff_path = diff_dir / (filename + ".diff")
        shutil.copy2(source, backup_path)
        by_id = {item["product_id"]: item["after"] for item in edits}
        for row in rows:
            product_id = str(row["id"])
            if product_id in by_id:
                row["image_match_status"] = by_id[product_id]
                row.pop("imageMatchStatus", None)
        serialized = json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n"
        proposed_path.write_text(serialized, encoding="utf-8")
        before_text = source.read_text(encoding="utf-8").splitlines(keepends=True)
        after_text = serialized.splitlines(keepends=True)
        diff_text = "".join(difflib.unified_diff(
            before_text, after_text, fromfile="a/" + filename, tofile="b/" + filename
        ))
        diff_path.write_text(diff_text, encoding="utf-8")
        file_manifest.append({
            "catalogue": filename,
            "change_count": len(edits),
            "source_sha256": sha256(source),
            "backup": str(backup_path.relative_to(output_dir)),
            "proposed": str(proposed_path.relative_to(output_dir)),
            "diff": str(diff_path.relative_to(output_dir)),
            "proposed_sha256": sha256(proposed_path),
        })

    manifest = {
        "format": "majorfit-image-review-patch-preview-v1",
        "status": "prepared_for_human_review_not_applied",
        "source_package": package_path.name,
        "repository": "tobby5300-dev/koseu-app",
        "total_change_count": len(changes),
        "catalogue_file_count": len(file_manifest),
        "source_catalogues_modified": False,
        "requires_human_code_review_and_separate_commit": True,
        "rollback": "Restore the exact file from backups/; source SHA-256 values are recorded below.",
        "files": file_manifest,
        "changes": [change for filename in CATALOGUES for change in staged[filename]],
    }
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("approval_package", type=Path)
    parser.add_argument("--catalog-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        manifest = prepare(args.approval_package, args.catalog_dir, args.output_dir)
    except PackageError as exc:
        parser.error(str(exc))
    print(json.dumps({
        "status": manifest["status"],
        "total_change_count": manifest["total_change_count"],
        "catalogue_file_count": manifest["catalogue_file_count"],
        "source_catalogues_modified": manifest["source_catalogues_modified"],
        "manifest": str(args.output_dir / "manifest.json"),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
