"""Synthetic host replay; never a measured GPU benchmark."""
import copy,json,pathlib,subprocess,sys,tempfile
entry=pathlib.Path(sys.argv[1]).resolve()/"tools/metal.py"
def record():
    return {"schema_version":1,"metric":"gpu_time_ms","quality_pass":True,"conditions_match":True,
            "pairs":[{"order":"AB" if i%2==0 else "BA","warmup_frames_each":120,
                      "baseline":{"run_id":f"a{i}","frame_times_ms":[10.0]*600},
                      "candidate":{"run_id":f"b{i}","frame_times_ms":[9.0]*600}} for i in range(5)]}
checks=0
with tempfile.TemporaryDirectory() as td:
    p=pathlib.Path(td)/"profile.json"
    def test(data,code,rec=None):
        global checks
        p.write_text(json.dumps(data))
        r=subprocess.run([sys.executable,str(entry),"advise",str(p)],capture_output=True,text=True,timeout=10)
        j=json.loads(r.stdout);assert r.returncode==code,(r.returncode,j)
        if rec:assert j["recommendation"]==rec and j["adoption_eligible"] is False and j["runtime"]=="NOT_RUN",j
        checks+=1
        return j
    good=record();j=test(good,0,"VERIFY_CANDIDATE_EVIDENCE")
    assert j["summary"]["median_gain_pct"]==10 and j["summary"]["energy_saving_pct"] is None
    assert j==test(good,0,"VERIFY_CANDIDATE_EVIDENCE")
    for field in ("quality_pass","conditions_match"):
        d=record();d[field]=False;test(d,3,"KEEP_BASELINE" if field=="quality_pass" else "INSUFFICIENT")
    for i in ("warmup","samples","without_BA","metric","pairs"):
        d=record()
        if i=="warmup":d["pairs"][0]["warmup_frames_each"]=119
        elif i=="samples":d["pairs"][0]["baseline"]["frame_times_ms"].pop()
        elif i=="without_BA":
            for c in d["pairs"]:c["order"]="AB"
        elif i=="metric":d["metric"]="cpu_submission_ms"
        else:d["pairs"].pop()
        test(d,3,"INSUFFICIENT")
    for x in (float("nan"),float("inf"),-1,True,0):
        d=record();d["pairs"][2]["baseline"]["frame_times_ms"][99]=x;test(d,2)
    d=record();d["pairs"][0]["candidate"]["run_id"]=d["pairs"][0]["baseline"]["run_id"];test(d,2)
    d=record()
    for c in d["pairs"]:c["candidate"]["frame_times_ms"]=[9.6]*600
    test(d,0,"KEEP_BASELINE")
    d=record();d["pairs"][0]["candidate"]["frame_times_ms"]=[9]*560+[11]*40
    test(d,0,"KEEP_BASELINE")
    d=record()
    for c in d["pairs"][:2]:c["candidate"]["frame_times_ms"]=[10]*600
    test(d,0,"KEEP_BASELINE")
print(f"PASS {checks} independent paired replay checks; synthetic timing, adoption disabled.")
