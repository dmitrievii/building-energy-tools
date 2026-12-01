"""F-Q fail-closed technical and residual review evidence.

No deployment. A catalogue match or a successful scientific test is not a
linguistic review. Review decisions must be tied to the exact audit inventory.
"""
import argparse
import hashlib
import json
import os
import subprocess
from collections import Counter
from pathlib import Path

ACCEPTED={"localized_verified","invariant_verified","canonical_machine_verified",
          "user_or_provider_content_verified","non_ui_verified"}
GROUPS=("report","browser","parity","domain")

def digest(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,
                                    separators=(",",":")).encode("utf-8")).hexdigest()

def queue(audit):
    inventory=audit["coverage_inventory"]
    candidates=[]
    for group,rows in (
        ("ui",inventory["ui_sites"]),
        ("widget",inventory["widget_sites"]),
        ("figure",inventory["figure_label_sites"]),
        ("unknown_key",inventory["unknown_literal_message_keys"]),
    ):
        for row in rows:
            # Even exact tokens and known adapters may occur in an inappropriate
            # context. Preserve all sites for review, including non-UI receivers.
            candidates.append({"group":group,"site":row})
    for locale,keys in audit["identical_to_english_review"].items():
        for key in keys:candidates.append({"group":"identical_catalogue","site":{"locale":locale,"key":key,"value":audit.get("identical_catalogue_values",{}).get(locale,{}).get(key)}})
    items={}
    for candidate in candidates:
        items[digest(candidate)]=candidate
    return items

def source_fingerprint():
    # Bind review to source and test content, not a self-referential commit SHA.
    root=Path(__file__).resolve().parents[3]
    content=subprocess.check_output(["git","ls-tree","-r","HEAD","--",
        "tools/climate_analyzer/app.py","tools/climate_analyzer/epw_climate_analyzer",
        "tools/climate_analyzer/scripts","tools/climate_analyzer/tests",
        "tools/climate_analyzer/requirements.txt",".github/workflows/climate-analyzer-r223-global.yml",
        ".github/workflows/climate-analyzer-r223-inventory.yml",".github/workflows/climate-analyzer-r223-shell.yml",
        ".github/workflows/climate-analyzer-r223-utci-q.yml",".github/workflows/climate-analyzer-r223-sky.yml",
        ".github/workflows/climate-analyzer-r223-fq5.yml",".github/workflows/climate-analyzer-r223-solar-final.yml","tools/climate_analyzer/docs/R223_FQ_catalogue_review.json",
        "tools/climate_analyzer/docs/R223_FQ_settings_review.json"],cwd=root)
    if not content:raise ValueError("Missing candidate source tree")
    return hashlib.sha256(content).hexdigest()

def catalogue_decisions(items,curated):
    decisions={}
    for candidate_id,candidate in items.items():
        if candidate["group"]!="identical_catalogue":continue
        site=candidate["site"]
        review=curated.get(site["locale"],{}).get(site["key"],{})
        if "value" in review and review["value"]==site.get("value") and review.get("disposition") in ACCEPTED and review.get("evidence"):
            decisions[candidate_id]={"disposition":review["disposition"],"evidence":review["evidence"]}
    return decisions

def evaluate(audit,review,technical,sha,source_sha,curated=None):
    items=queue(audit)
    fingerprint=digest(items)
    decisions=review.get("decisions",{}) if isinstance(review,dict) and review.get("inventory_sha256")==fingerprint else {}
    if not isinstance(decisions,dict):decisions={}
    static={}
    for entry in audit.get("verified_settings_sites",[]):
        key=digest({"group":"ui","site":entry["site"]})
        if key in items:static[key]={"disposition":entry["disposition"],"evidence":entry["evidence"]}
    for entry in audit.get("verified_widget_sites",[]):
        key=digest({"group":"widget","site":entry["site"]})
        if key in items:static[key]={"disposition":entry["disposition"],"evidence":entry["evidence"]}
    for entry in audit.get("verified_figure_sites",[]):
        key=digest({"group":"figure","site":entry["site"]})
        if key in items:static[key]={"disposition":entry["disposition"],"evidence":entry["evidence"]}
    decisions={**catalogue_decisions(items,curated or {}),**static,**decisions}
    valid={}
    for key,value in decisions.items():
        if key in items and isinstance(value,dict) and value.get("disposition") in ACCEPTED and isinstance(value.get("evidence"),str) and value["evidence"].strip():
            valid[key]=value
    unresolved=[key for key in items if key not in valid]
    # Unknown literal keys cannot be waved through as translated UI. Resolve
    # the code or establish explicitly that a candidate is not a translator call.
    invalid_unknown=[key for key,v in valid.items() if items[key]["group"]=="unknown_key" and v["disposition"]!="non_ui_verified"]
    technical_pass=all(technical.get(k)=="success" for k in GROUPS)
    runtime_review=review.get("runtime_review",{}) if isinstance(review,dict) and review.get("inventory_sha256")==fingerprint else {}
    # Residual runtime / direct chart builder verification is independent of
    # the static inventory, including domain-specific browser and export review.
    runtime_pass=(isinstance(runtime_review,dict) and runtime_review.get("source_sha256")==source_sha
                  and all(isinstance(runtime_review.get(k),str) and runtime_review[k].strip()
                          for k in ("dynamic_messages","direct_figure_builders","chart_local_state","domain_browser","linguistic_review")))
    admitted=technical_pass and not unresolved and not invalid_unknown and runtime_pass
    return {"candidate_sha":sha,"source_sha256":source_sha,"technical":technical,"technical_pass":technical_pass,
            "inventory_sha256":fingerprint,"candidate_count":len(items),
            "candidate_groups":dict(Counter(v["group"] for v in items.values())),
            "reviewed":len(valid),"unresolved":len(unresolved),"invalid_unknown":invalid_unknown,
            "runtime_review_complete":bool(runtime_pass),"production_admitted":bool(admitted),
            "unresolved_items":[{"id":key,**items[key]} for key in unresolved]}

def qualification_status(result,gate="release"):
    """Candidate qualification is distinct from final production admission.

    Missing, failed or invalid technical evidence blocks both modes.
    Open residual review is allowed only in explicit candidate mode.
    The existing release decision and complete evidence ledger remain intact.
    """
    if gate not in ("candidate","release"):
        raise ValueError("Unknown qualification gate")
    residual=result.get("unresolved_items")
    unknown=result.get("invalid_unknown")
    technical=result.get("technical")
    evidence_valid=(isinstance(residual,list) and isinstance(unknown,list)
                    and isinstance(technical,dict)
                    and type(result.get("unresolved")) is int
                    and result["unresolved"]==len(residual)
                    and all(isinstance(item,dict) and "group" in item for item in residual))
    candidate=(evidence_valid and result.get("technical_pass") is True
               and all(technical.get(k)=="success" for k in GROUPS)
               and not unknown and not any(item["group"]=="unknown_key" for item in residual)
               and "error" not in result)
    release=(candidate and result.get("production_admitted") is True
             and not residual and result.get("runtime_review_complete") is True)
    status=("RELEASE_ADMITTED" if release else
            "TECHNICALLY_QUALIFIED_REVIEW_OPEN" if candidate else
            "TECHNICAL_OR_EVIDENCE_BLOCKED")
    return {"gate_mode":gate,"candidate_qualified":bool(candidate),
            "release_admitted":bool(release),"qualification_status":status,
            "gate_pass":bool(candidate if gate=="candidate" else release)}

def enforce_gate(result):
    if not result.get("gate_pass"):
        raise SystemExit("QUALIFICATION BLOCKED: "+result.get("qualification_status","MISSING_EVIDENCE"))
    print("PASS "+result["gate_mode"]+" gate: "+result["qualification_status"],flush=True)
    if not result["release_admitted"]:
        print("PRODUCTION NOT ADMITTED: residual linguistic/runtime review remains open",flush=True)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--audit",type=Path,required=True)
    parser.add_argument("--review",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--gate",choices=("candidate","release"),default="release")
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    technical={k:os.environ.get("FQ_"+k.upper(),"missing") for k in GROUPS}
    sha=os.environ.get("GITHUB_SHA","unverified")
    try:
        audit=json.loads(args.audit.read_text(encoding="utf-8"))
        review=json.loads(args.review.read_text(encoding="utf-8")) if args.review.exists() else {}
        catalogue_path=args.review.with_name("R223_FQ_catalogue_review.json")
        curated=json.loads(catalogue_path.read_text(encoding="utf-8")) if catalogue_path.exists() else {}
        result=evaluate(audit,review,technical,sha,source_fingerprint(),curated)
    except (OSError,ValueError,KeyError,TypeError,subprocess.CalledProcessError) as exc:
        result={"candidate_sha":sha,"technical":technical,"production_admitted":False,
                "error":str(exc)}
    result.update(qualification_status(result,args.gate))
    (args.output/"admission.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if k!="unresolved_items"},ensure_ascii=False,indent=2))
    enforce_gate(result)

if __name__=="__main__":
    main()
