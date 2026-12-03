"""Release candidate profile. Does not authorize public publication."""
import os
PROFILE="IGE_R235_RELEASE_PROFILE"
FLAGS=("IGE_R235_MEASURED","IGE_R235B_SCIENCE","IGE_R235C_COMPARE")

def configure(environ=None):
    env=os.environ if environ is None else environ
    if env.get(PROFILE)!="1":return False
    conflicts=[k for k in FLAGS if env.get(k,"1")!="1"]
    if conflicts:raise ValueError("Conflicting R2.35 release switches: "+", ".join(conflicts))
    for k in FLAGS:env[k]="1"
    return True
