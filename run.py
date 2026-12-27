#!/usr/bin/env python3
"""Dispatch host verification; unsupported suite requests fail closed."""
import argparse
import json
import pathlib
import subprocess
import sys

ap=argparse.ArgumentParser()
ap.add_argument("--suite",required=True,choices=("host","build","runtime","agent","release"))
ap.add_argument("--skill",type=pathlib.Path,default=pathlib.Path(__file__).resolve().parent.parent/"metal-rendering-expert-skill")
ap.add_argument("--device")
args=ap.parse_args()
if args.suite!="host":
    print(json.dumps({"status":"BLOCKED","suite":args.suite,"runtime":"NOT_RUN","release_eligible":False,
                      "reason":{"build":"Not wired to an approved Apple SDK build runner.",
                                "runtime":"No independently verified physical Apple device runner.",
                                "agent":"Blind independent evaluation not provisioned.",
                                "release":"Build, runtime and independent evaluation gates outstanding."}[args.suite]}))
    sys.exit(3)
entry=args.skill/"tools/metal.py"
if not entry.is_file():
    ap.error("provide --skill pointing to an unpacked skill checkout")
result=subprocess.run([sys.executable,str(pathlib.Path(__file__).with_name("verify.py")),str(args.skill)])
if result.returncode:
    sys.exit(result.returncode)
result=subprocess.run([sys.executable,str(args.skill/"tools/render_routes.py"),"--check"])
if result.returncode:
    sys.exit(result.returncode)
result=subprocess.run([sys.executable,str(pathlib.Path(__file__).with_name("abi_tile.py")),str(args.skill)])
if result.returncode:
    sys.exit(result.returncode)
result=subprocess.run([sys.executable,str(pathlib.Path(__file__).with_name("paired_timing.py")),str(args.skill)])
if result.returncode:
    sys.exit(result.returncode)
result=subprocess.run([sys.executable,str(pathlib.Path(__file__).with_name("frame_ring.py")),str(args.skill)])
if result.returncode:
    sys.exit(result.returncode)
print(json.dumps({"status":"PASS","suite":"host","text_route_parity":True,"runtime":"NOT_RUN","release_eligible":False}))
