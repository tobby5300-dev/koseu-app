#!/usr/bin/env python3
"""Validate all MAJORFIT product catalogues and cross-file uniqueness.

Structural validation only: this script cannot prove a product URL is live,
the displayed price is current, or an image depicts the listed product.
"""
from __future__ import annotations
import argparse, json, re, sys
from datetime import date, datetime, timezone, timedelta

KST = timezone(timedelta(hours=9))
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FILES = [ROOT/"data/products.json", ROOT/"data/products-ably.json", ROOT/"data/products-temuali.json"]
KINDS={"outer","top","bottom","shoes"}; GENDERS={"M","F"}
OCC={"daily","work","date","formal"}; SEASONS={"spring","summer","fall","winter"}; SEASON_ALIASES={"autumn","spring/autumn"}
SITES={"무신사","29CM","SSF샵","테무","쿠팡","네이버쇼핑","알리익스프레스","에이블리","지그재그","W컨셉"}
ID_RE=re.compile(r"^(?:[a-z0-9]+-[A-Za-z0-9]+|p-[0-9a-f]{10})$")

def https_url(v):
    try:
        u=urlsplit(v) if isinstance(v,str) else None
        return bool(u and u.scheme=="https" and u.hostname and not u.username and not u.password and not any(c.isspace() for c in v))
    except ValueError: return False

def image_ref(v):
    if not isinstance(v,str) or len(v)<20: return False
    if v.startswith("https://"): return https_url(v)
    return bool(re.match(r"^data:image/[a-zA-Z0-9.+-]+(?:;[^,]*)?,.+$",v,re.S))

def valid_check_date(v):
    """Accept ISO dates or timezone-aware ISO datetimes; reject naive/future timestamps."""
    if not isinstance(v, str) or not v.strip():
        return False
    value = v.strip()
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            return date.fromisoformat(value) <= datetime.now(KST).date()
        observed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if observed.tzinfo is None or observed.utcoffset() is None:
            return False
        return observed.astimezone(KST) <= datetime.now(KST) + timedelta(minutes=5)
    except ValueError:
        return False

def load(path):
    d=json.loads(path.read_text(encoding="utf-8"))
    if isinstance(d,list): return d,None
    if isinstance(d,dict) and isinstance(d.get("products"),list): return d["products"],d
    raise ValueError(f"{path}: expected array or object containing products array")

def validate(path, ids, urls):
    products,meta=load(path); errors=[]; warnings=[]
    if not products: errors.append(f"{path.name}: empty products array")
    if meta is not None and "count" in meta and (not isinstance(meta["count"],int) or isinstance(meta["count"],bool)):
        errors.append(f"{path.name}: metadata count must be an integer")
    for i,p in enumerate(products):
        loc=f"{path.name}[{i}]"
        if not isinstance(p,dict): errors.append(f"{loc}: expected object"); continue
        for k in ("id","kind","gender","brand","name","site","url","img"):
            if not isinstance(p.get(k),str) or not p[k].strip(): errors.append(f"{loc}: missing string {k}")
        if p.get("kind") not in KINDS: errors.append(f"{loc}: invalid kind")
        if p.get("gender") not in GENDERS: errors.append(f"{loc}: invalid gender")
        for k,allowed in (("occ",OCC),("season",SEASONS)):
            v=p.get(k)
            if not isinstance(v,list) or any(x not in (allowed | SEASON_ALIASES if k=="season" else allowed) for x in v): errors.append(f"{loc}: invalid {k}")
            elif len(v)!=len(set(v)): errors.append(f"{loc}: duplicate {k} tags")
            elif k=="occ" and not v: errors.append(f"{loc}: at least one occasion tag is required")
            elif k=="season" and not v: warnings.append(f"{loc}: season untagged; no season-specific evidence (do not infer)")
            elif k=="season" and any(x in SEASON_ALIASES for x in v): warnings.append(f"{loc}: legacy season alias; app normalizes autumn/spring-autumn at runtime")
        for field in ("price_checked_at", "stock_checked_at", "url_checked_at", "image_checked_at"):
            if field in p and not valid_check_date(p[field]):
                errors.append(f"{loc}: {field} must be a valid ISO date or timezone-aware datetime not in the future")
        if "image_match_status" in p and p["image_match_status"] not in {"unverified", "matched", "mismatch", "unclear"}:
            errors.append(f"{loc}: invalid image_match_status")
        price=p.get("price")
        if not isinstance(price,int) or isinstance(price,bool): errors.append(f"{loc}: price must be integer")
        elif price<1000: errors.append(f"{loc}: price below 1,000 KRW")
        elif price>2000000: warnings.append(f"{loc}: premium price {price:,} KRW; review manually")
        if not isinstance(p.get("color"),str) or not p.get("color","").strip(): warnings.append(f"{loc}: color missing; do not infer")
        pid=p.get("id")
        if isinstance(pid,str) and pid:
            if not ID_RE.match(pid): errors.append(f"{loc}: malformed id {pid!r}")
            if pid in ids: errors.append(f"{loc}: duplicate id across catalogues (also {ids[pid]})")
            else: ids[pid]=str(path)
        url=p.get("url")
        if isinstance(url,str) and url:
            if not https_url(url): errors.append(f"{loc}: URL must be absolute HTTPS without credentials/whitespace")
            if url in urls: errors.append(f"{loc}: duplicate URL across catalogues (also {urls[url]})")
            else: urls[url]=str(path)
        if not image_ref(p.get("img")): errors.append(f"{loc}: invalid-looking img URL/data URI")
        if p.get("site") and p["site"] not in SITES: warnings.append(f"{loc}: unknown seller label {p['site']!r}")
    return len(products),errors,warnings

def metadata_count_valid(path, meta, file_count, combined_total, full_catalogue_set):
    if meta is None or "count" not in meta:
        return True
    count=meta.get("count")
    if not isinstance(count,int) or isinstance(count,bool):
        return False
    allowed={file_count}
    # products.json has used either its own array length or the merged total.
    # Accept both only when all three catalogues are part of this validation.
    if path.name=="products.json" and full_catalogue_set:
        allowed.add(combined_total)
    return count in allowed

def main():
    ap=argparse.ArgumentParser(description="Validate all MAJORFIT catalogues")
    ap.add_argument("files",nargs="*",help="Optional catalogue paths; defaults to all app catalogues")
    ap.add_argument("--quiet",action="store_true")
    a=ap.parse_args(); paths=[Path(x) for x in a.files] if a.files else DEFAULT_FILES
    ids={}; urls={}; errors=[]; warnings=[]; total=0; file_counts={}
    for path in paths:
        if not path.exists(): errors.append(f"missing catalogue: {path}"); continue
        try:
            n,e,w=validate(path,ids,urls); total+=n; file_counts[path.name]=n; errors+=e; warnings+=w
            if not a.quiet: print(f"{path}: {n:,} items")
        except (OSError,ValueError,json.JSONDecodeError) as ex: errors.append(str(ex))
    full_catalogue_set={p.name for p in paths} >= {p.name for p in DEFAULT_FILES}
    for path in paths:
        if path.name not in file_counts: continue
        try:
            _,meta=load(path)
            if not metadata_count_valid(path,meta,file_counts[path.name],total,full_catalogue_set):
                allowed=f"file count {file_counts[path.name]}"+(f" or merged total {total}" if path.name=="products.json" and full_catalogue_set else "")
                errors.append(f"{path.name}: metadata count {meta.get('count') if meta else None} must match {allowed}")
        except (OSError,ValueError,json.JSONDecodeError) as ex: errors.append(str(ex))
    print(f"Total: {total:,} · unique IDs: {len(ids):,} · unique URLs: {len(urls):,}")
    for w in warnings: print("WARN  "+w)
    for e in errors: print("ERROR "+e)
    print(f"{len(errors)} errors · {len(warnings)} warnings — {'PASS' if not errors else 'FAIL'}")
    return 1 if errors else 0
if __name__=="__main__": sys.exit(main())
