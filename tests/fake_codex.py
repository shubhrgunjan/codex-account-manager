#!/usr/bin/env python3
"""Small offline stand-in for Codex. Only writes under a temporary HOME."""

import json
import os
import sys
from pathlib import Path

home = Path(os.environ["CODEX_HOME"])
assert home.is_relative_to(Path.home())
assert not any(os.getenv(k) for k in ("OPENAI_API_KEY", "CODEX_API_KEY", "CODEX_ACCESS_TOKEN"))
assert sys.argv[1] == "--no-daemon"
marker = home / "signed-in"
args = sys.argv[2:]


def serve():
    for line in sys.stdin:
        msg = json.loads(line)
        method = msg["method"]
        if method == "initialized":
            continue
        if method == "initialize":
            response = {}
        elif method == "account/read":
            email = None if home.name == "missing" else f"{marker.read_text()}@example.com"
            response = {"account": dict(type="chatgpt", planType="plus", email=email)}
        elif method == "account/rateLimits/read":
            (home / "queried").touch()
            if home.name == "expired":
                print(
                    json.dumps(dict(id=msg["id"], error=dict(message="401 sensitive info"))),
                    flush=True,
                )
                continue
            if home.name == "work":
                response = dict(
                    rateLimits=dict(primary=dict(usedPercent=100, windowDurationMins=10080))
                )
            else:
                snap = dict(
                    limitId="codex",
                    primary=dict(usedPercent=25, windowDurationMins=300, resetsAt=1900000000),
                    secondary=dict(usedPercent=50, windowDurationMins=10080, resetsAt=1900300000),
                )
                response = dict(
                    accountId="opaque-id",
                    rateLimits=snap,
                    rateLimitsByLimitId=dict(
                        codex=snap, extra=dict(primary=dict(usedPercent=50, windowDurationMins=60))
                    ),
                    ordinaryUsageAllowed=True,
                    rateLimitResetCredits=dict(availableCount=0 if home.name == "zero" else 2),
                )
        else:
            raise AssertionError(method)
        print(json.dumps({"method": "unrelated_notification"}))
        print(json.dumps(dict(id=msg["id"], result=response)), flush=True)


if args == ["login", "status"]:
    if not marker.exists():
        sys.exit("Not logged in")
elif args == ["app-server", "--stdio"]:
    assert marker.exists()
    serve()
elif args[:1] == ["login"]:
    assert args in [["login"], ["login", "--device-auth"]]
    marker.write_text(home.name)
elif args == ["logout"]:
    marker.unlink()
else:
    print(json.dumps([str(home), args]))
