"""Measured Climate production defaults; does not change public publication policy."""
import os
PROFILE="IGE_R235_RELEASE_PROFILE"
FLAGS=("IGE_R235_MEASURED","IGE_R235B_SCIENCE","IGE_R235C_COMPARE")

def configure(environ=None,*,default=False):
    """Default admission for a normal release launch; explicit flags retain test/rollback control."""
    env=os.environ if environ is None else environ
    # Explicit profile 0 disables implicit admission. Existing individual
    # feature switches remain authoritative for isolated qualification runs.
    if PROFILE not in env and default and not any(k in env for k in FLAGS):
        env[PROFILE]="1"
    if env.get(PROFILE)!="1":return False
    conflicts=[k for k in FLAGS if env.get(k,"1")!="1"]
    if conflicts:raise ValueError("Conflicting R2.35 release switches: "+", ".join(conflicts))
    for k in FLAGS:env[k]="1"
    # Preserve the R2.35 profile/manifest contract and explicit R2.36 rollback.
    env.setdefault("IGE_R236_STARTUP","1")
    # Independent rollback retains the qualified legacy provider route.
    env.setdefault("IGE_R237_CANONICAL","1")
    return True
