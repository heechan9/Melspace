"""Bind each report to the normalized input identities and exact UTF-8 code."""
from hashlib import sha256
import json
from pathlib import Path
from review_allocation import PLAN, PLAN_SHA256, check_plan

ROOT = Path(__file__).parent
ARCHIVE = "6084d3ee3906381f2c98aa3773b6b2d77c82413503faa78f962196582e873733"


def evidence(name):
    dependencies = {"evidence", "review_allocation", "fusion", name}
    meta = {"protocol_commit": "e5dfb96efa24dc7a72972884ab7cee93afaceaef"}
    if name == "external":
        dependencies.update(["point_models", "evaluate"])
        meta["amendment_commit"] = "54040c4b00993a181601fedc701efb117887989b"
    else:
        plan = json.loads(PLAN.read_bytes())
        check_plan(plan)
        meta.update(archive_sha256=ARCHIVE, plan_sha256=PLAN_SHA256,
                    temporal_sha256=plan["temporal_sha256"], labels_sha256=plan["labels_sha256"])
        if name == "point_models":
            dependencies.add("evaluate")
    meta["source_sha256_lf"] = {
        f: sha256((ROOT / (f + ".py")).read_text(encoding="utf8").encode()).hexdigest()
        for f in sorted(dependencies)}
    return meta
