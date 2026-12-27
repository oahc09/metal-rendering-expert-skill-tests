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
# Synthetic receipt integrity cases; no private blind data or hardware provenance.
import hashlib
with tempfile.TemporaryDirectory() as td:
    root=pathlib.Path(td); case=root/"case";case.mkdir();man=case/"manifest.json";index=root/"index.json"
    pins={"skill_commit":"a"*40,"tests_commit":"b"*40,"package_sha256":"c"*64}
    plan={"schema_version":1,"expected":{**pins,"suite":"host"},"receipts":["case/manifest.json"]}
    index.write_text(json.dumps(plan))
    def probe(m, code, **fields):
        man.write_text(json.dumps(m))
        return call(["validate",str(index)],code,fields)
    def art(role,contents):
        p=case/(role+".txt");p.write_text(contents)
        return {"role":role,"path":p.name,"sha256":hashlib.sha256(p.read_bytes()).hexdigest()}
    good={**pins,"run_id":"public-control","suite":"host","status":"PASS","artifacts":[art("run-log","host output")]}
    probe(good,0,release_eligible=False,runtime="NOT_RUN")
    bad=copy.deepcopy(good);bad["skill_commit"]="f"*40;probe(bad,1,rule_ids=["R30"])
    bad=copy.deepcopy(good);bad["artifacts"][0]["sha256"]="0"*64;probe(bad,1,rule_ids=["R30"])
    plan["receipts"]*=2;index.write_text(json.dumps(plan));probe(good,1,rule_ids=["R30"])
    plan["receipts"]=plan["receipts"][:1];index.write_text(json.dumps(plan))
    physical={**good,"suite":"runtime","device_kind":"simulator","backend":"Metal",
              "artifacts":good["artifacts"]+[art(role,"format-only "+role) for role in
              ("reference-image","actual-image","diff-image","numeric-diff","device-probe")]}
    plan["expected"]["suite"]="runtime";index.write_text(json.dumps(plan));probe(good,1,rule_ids=["R30"])
    probe(physical,1,rule_ids=["R30"])
    physical["device_kind"]="physical";probe(physical,0,release_eligible=False)
    (case/"actual-image.txt").unlink();probe(physical,1,rule_ids=["R30"])
    bad=copy.deepcopy(good);bad["artifacts"][0]["path"]="../other-project";probe(bad,2,status="INVALID")
with tempfile.TemporaryDirectory() as td:
    path=pathlib.Path(td)/"test.json"
    base={"schema_version":1,"request":"memoryless-depth-attachment","platform":"macOS","sdk_version":"13.3",
          "os_version":"13.1","descriptor":{"pixel_format":"depth32Float","samples":1},"apple_family_1":True,
          "sample_count_supported":True,"matching_attachment_allocated":True}
    def cap(row,code,status):
        path.write_text(json.dumps(row))
        call(["capability",str(path)],code,{"status":status,"evidence_level":"REPLAY","runtime":"NOT_RUN"})
    for name in ("Apple","Intel/AMD","unknown"):
        for field in (None,"platform","sdk_version","os_version","descriptor","apple_family_1","sample_count_supported","matching_attachment_allocated"):
            row={**base,"display_name":name}
            if name=="Intel/AMD":row["apple_family_1"]=False;row["matching_attachment_allocated"]=None
            if name=="unknown":row["apple_family_1"]=None
            if field:row.pop(field)
            code=1 if name=="Intel/AMD" and field!="apple_family_1" else 0 if name=="Apple" and field is None else 3
            cap(row,code,{0:"PASS",1:"FAIL",3:"UNKNOWN"}[code])
    cap({**base,"os_version":"10.15.7"},1,"FAIL")
    cap({**base,"descriptor":{"pixel_format":"depth32Float","samples":4}},3,"UNKNOWN")
    cap({**base,"matching_attachment_allocated":False},1,"FAIL")
print(f"PASS {checks} independent public CLI invocations. Host-only; no Apple SDK, GPU, or blind benchmark claim.")
