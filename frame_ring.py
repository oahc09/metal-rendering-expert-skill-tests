"""Black-box ordinary frame ownership replay; no Metal device involved."""
import copy,json,pathlib,subprocess,sys,tempfile
entry=pathlib.Path(sys.argv[1]).resolve()/"tools/metal.py"
checks=0
with tempfile.TemporaryDirectory() as td:
    p=pathlib.Path(td)/"trace.json"
    def run(trace,code,fields):
        global checks
        p.write_text(json.dumps(trace))
        r=subprocess.run([sys.executable,str(entry),"submission",str(p)],text=True,capture_output=True,timeout=10)
        j=json.loads(r.stdout);assert r.returncode==code and all(j.get(k)==v for k,v in fields.items()), (r.returncode,j)
        assert j["runtime"]=="NOT_RUN"
        checks+=1
        return j
    def trace(n,frames):
        records=[];owned={};counts=[0]*n;na=0;ne=0
        def event(s,a,**kwargs):records.append(dict(action=a,slot=s,generation=counts[s],**kwargs))
        for frame in range(frames):
            s=frame%n
            if s in owned:
                event(s,"complete",status=owned.pop(s))
            counts[s]+=1;event(s,"acquire",frame=frame)
            if frame%17==0:
                event(s,"cancel",reason="no_drawable")
                na+=1;continue
            event(s,"begin_encoder");event(s,"end_encoder");event(s,"submit")
            owned[s]="error" if frame%13==0 else "success"
            ne+=owned[s]=="error"
        for s in owned:event(s,"complete",status=owned[s])
        records.append({"action":"shutdown"})
        return {"schema_version":1,"queue":"MTLCommandQueue","slots":n,"events":records},{"completed":frames-na,
            "cancelled_before_submit":na,"completion_errors":ne,"peak_submitted":n,"last_generation":counts,"owned_slots":0,"shutdown":True}
    for n in (1,2,3):
        d,stats=trace(n,1000)
        j=run(d,0,{"status":"PASS","stats":stats})
    d,_=trace(2,12)
    run({**d,"queue":"MTL4CommandQueue"},3,{"status":"UNKNOWN"})
    missing=copy.deepcopy(d);missing["events"].pop();run(missing,3,{"status":"UNKNOWN"})
    # Exercise normal abort/recovery and simple event ordering diagnostics as host data.
    single={"schema_version":1,"queue":"MTLCommandQueue","slots":1,"events":[
        {"action":"acquire","frame":0,"slot":0,"generation":1},{"action":"begin_encoder","slot":0,"generation":1},
        {"action":"end_encoder","slot":0,"generation":1},{"action":"cancel","slot":0,"generation":1,"reason":"aborted"},{"action":"shutdown"}]}
    run(single,0,{"status":"PASS"})
    duplicate=copy.deepcopy(single);duplicate["events"].insert(3,copy.deepcopy(duplicate["events"][2]))
    j=run(duplicate,1,{"status":"FAIL"});assert j["issues"][0]["event_index"]==3
    shutdown=copy.deepcopy(single);shutdown["events"]=shutdown["events"][:3]+[{"action":"shutdown"}]
    run(shutdown,1,{"status":"FAIL"})
print(f"PASS {checks} independent submission checks; 3,000 synthetic frame acquisitions.")
