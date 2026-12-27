#!/usr/bin/env python3
"""Public independent black-box tests. Pass the skill checkout as the sole argument."""
import copy
import json
import pathlib
import subprocess
import sys
import tempfile

entry = pathlib.Path(sys.argv[1]).resolve() / "tools/metal.py"
checks = 0


def call(args, code, fields):
    global checks
    p = subprocess.run([sys.executable, str(entry), *args], capture_output=True, text=True, timeout=10)
    try:
        j = json.loads(p.stdout)
    except ValueError as e:
        raise AssertionError((args, p.stdout, p.stderr)) from e
    assert p.returncode == code and all(j.get(k)==v for k,v in fields.items()), (args,p.returncode,fields,j)
    for key in ("schema_version","status","rule_ids","evidence_refs","unknowns","next_check"):
        assert key in j, (args,key)
    checks += 1
    return j


# The nine semantic families include both languages and realistic user phrasing.
families = {
"concept":["Explain Apple GPU tile memory","MSL 向量是什么","Metal 为什么需要 encoder","MTLDevice 原理","Metal 解释 attachment","Metal difference between device and queue"],
"api":["Metal 的 API 可用性","MSL symbol 名称确认","MTLCommandQueue","Metal declaration for a store action","Metal 签名和重载","Metal 接口返回值"],
"implementation":["Metal 编写离屏三角形","MSL 如何写顶点阶段","Metal 实现帧环","Metal implement a clear pass","Metal write a pipeline","Apple GPU add a blit"],
"diagnosis":["后处理深度花屏","Metal 黑屏从哪看","Metal 水面闪烁","Metal diagnose missing object","MSL output corrupt","Apple GPU depth post artifact"],
"performance":["Metal 帧率低","Metal 优化 overdraw","Apple GPU 带宽估算","Metal latency spikes","Metal 耗时不稳定","Metal profile encoder work"],
"architecture":["Metal 渲染架构","MSL 管线设计","Metal render graph design","Apple GPU tradeoff between paths","Metal 设计选型","Metal architecture for a renderer"],
"migration":["Vulkan 迁移 Metal","OpenGL 移植 Metal","port to Metal from GLES","Metal migration from GL","Metal 迁到 Metal 4","translate from Vulkan to Metal"],
"source-review":["Metal 源码中 cache 怎么做","Metal 审查源文件","Apple GPU source review pipeline","Metal code review queue teardown","MSL inspect source","Metal audit source without changes"],
"acceptance":["Metal 验收结论","Metal 签收条件","Metal evidence needed","Metal verify a submitted record","Metal release gate checklist","Metal 回执缺什么"]}
for intent, cases in families.items():
    for case in cases:
        call(["route",case],0,{"intent":intent,"mode":"advice"})
for case in ["Vulkan depth post artifact","WebGPU 深度后处理花屏","GLES 黑屏","D3D12 源码审查","给我做个网页","compile WGSL"]:
    call(["route",case],3,{"intent":"outside","mode":"advice"})
call(["route","后处理深度花屏"],0,{"modules":["M07","M05","M06"]})
for key in ("MTLStorageMode.memoryless","MTLStorageModeMemoryless","MTLStoreAction.dontCare","MTLTextureUsageShaderRead"):
    call(["api",key],0,{"evidence_level":"apple-documentation-not-sdk"})
for key in ("MTLStorageModeMagic","MTLTextureUsageShaderRaed","MTLStoreAction.dontcare"):
    call(["api",key],3,{"status":"UNKNOWN","rule_ids":["R01"]})
call(["doctor"],3,{"runtime":"NOT_RUN"})
frame={"schema_version":1,"queue":"MTLCommandQueue","resources":[{"id":"z","storage":"memoryless","samples":1}],
       "passes":[{"id":"g","writes":["z"],"store":"dontCare"},{"id":"f","reads":["z"]}]}
with tempfile.TemporaryDirectory() as tmp:
    path=pathlib.Path(tmp)/"frame.json"
    def replay(f, code, **fields):
        path.write_text(json.dumps(f))
        return call(["graph",str(path)],code,fields)
    replay(frame,1,rule_ids=["R07","R25"],edges=[["g","z","f"]])
    q=copy.deepcopy(frame);q["resources"][0]["storage"]="private"
    replay(q,1,rule_ids=["R25"])
    q["passes"][0]["store"]="store";replay(q,0,rule_ids=[],runtime="NOT_RUN")
    q["passes"][0].pop("store");replay(q,3,status="UNKNOWN")
    q=copy.deepcopy(frame);q["passes"][1]["reads"]=[];replay(q,0,edges=[])
    q=copy.deepcopy(frame);q["queue"]="MTL4CommandQueue";replay(q,3,status="UNKNOWN")
    for samples in [4,True,0]:
        q=copy.deepcopy(frame);q["resources"][0]["samples"]=samples;replay(q,3,status="UNKNOWN")
    for field,item in [("resources",[{"id":"z"},{"id":"z"}]),("passes",[{"id":"g","reads":["missing"]}]),("schema_version",True),("passes",[])]:
        q=copy.deepcopy(frame);q[field]=item;replay(q,2,status="INVALID")
    q=copy.deepcopy(frame);q["passes"].insert(1,{"id":"overwrite","writes":["z"],"store":"store"})
    replay(q,1,rule_ids=["R07"],edges=[["overwrite","z","f"]])
print(f"PASS {checks} independent public CLI invocations. Host-only; no Apple SDK, GPU, or blind benchmark claim.")
