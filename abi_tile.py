"""Public independent host acceptance: C++17 measured mirror structs, not Apple SDK ABI."""
import copy,json,pathlib,subprocess,sys,tempfile
entry=pathlib.Path(sys.argv[1]).resolve()/"tools/metal.py"
checks=0
with tempfile.TemporaryDirectory() as td:
    root=pathlib.Path(td)
    source=root/"measure.cpp";exe=root/"measure"
    types={
      "float":("float",4),"half":("H",2),"int":("std::int32_t",4),"uint":("std::uint32_t",4),
      "float2":("F2",8),"float3":("F3",16),"float4":("F4",16),"packed_float2":("PF2",4),"packed_float3":("PF3",4),"packed_float4":("PF4",4),
      "half2":("H2",4),"half3":("H3",8),"half4":("H4",8),"packed_half3":("PH3",2),
      "int3":("I3",16),"uint2":("U2",8),"float2x3":("M23",16),"float3x2":("M32",8),"float3x3":("M33",16),"float4x4":("M44",16),"half3x3":("HM33",8)
    }
    structs="""
#include <cstddef>
#include <cstdint>
#include <iostream>
struct H {std::uint16_t x;};
struct alignas(8) F2{float v[2];};
struct alignas(16) F3{float v[3];};
struct alignas(16) F4{float v[4];};
struct PF2{float v[2];};
struct PF3{float v[3];};
struct PF4{float v[4];};
struct alignas(4) H2{H v[2];};
struct alignas(8) H3{H v[3];};
struct alignas(8) H4{H v[4];};
struct PH3{H v[3];};
struct alignas(16) I3{std::int32_t v[3];};
struct alignas(8) U2{std::uint32_t v[2];};
struct M23{F3 column[2];};
struct M32{F2 column[3];};
struct M33{F3 column[3];};
struct M44{F4 column[4];};
struct HM33{H3 column[3];};
template <typename T> void measure(){
    struct Frame{float marker;T data[3];std::uint32_t end;};
    std::cout<<sizeof(Frame)<<" "<<alignof(Frame)<<" "<<offsetof(Frame,marker)<<" "<<offsetof(Frame,data)<<" "<<offsetof(Frame,end)<<" "<<sizeof(T)<<"\\n";
}
int main(){
"""
    source.write_text(structs+"\n".join("measure<"+v[0]+">();" for v in types.values())+"\n}\n")
    subprocess.run(["c++","-std=c++17","-Wall","-Wextra","-Werror",str(source),"-o",str(exe)],check=True)
    measured=subprocess.run([str(exe)],check=True,text=True,capture_output=True).stdout.splitlines()
    assert len(measured)==len(types)
    f=root/"input.json"
    def test(command,data,code,fields):
        global checks
        f.write_text(json.dumps(data))
        p=subprocess.run([sys.executable,str(entry),command,str(f)],text=True,capture_output=True,timeout=10)
        j=json.loads(p.stdout)
        assert p.returncode==code and all(j.get(k)==v for k,v in fields.items()), (command,data,j,p.stderr)
        assert j["runtime"]=="NOT_RUN"
        checks+=1
        return j
    layouts=[]
    for typ,line in zip(types,measured):
        size,alignment,first,middle,last,stride=map(int,line.split())
        frame={"schema_version":1,"fields":[{"name":"marker","type":"float"},{"name":"data","type":typ,"count":3},{"name":"end","type":"uint"}],
             "host_layout":{"size":size,"alignment":alignment,"offsets":{"marker":first,"data":middle,"end":last},"strides":{"marker":4,"data":stride,"end":4}}}
        j=test("abi",frame,0,{"status":"PASS"})
        layouts.append(frame)
        assert j["layout"]["fields"]["data"]["element_stride"]==stride
    for field in layouts[:10]:
        bad=copy.deepcopy(field);bad["host_layout"]["offsets"]["end"]+=4
        test("abi",bad,1,{"rule_ids":["R10"],"issues":["end.offset"]})
    bad=copy.deepcopy(layouts[6]);bad["host_layout"]["strides"]["data"]=12
    test("abi",bad,1,{"rule_ids":["R10"],"issues":["data.element_stride"]})
    bad=copy.deepcopy(layouts[0]);bad.pop("host_layout");test("abi",bad,3,{"status":"UNKNOWN"})
    bad=copy.deepcopy(layouts[0]);bad["fields"][1]["type"]="custom_payload";test("abi",bad,3,{"layout":{}})
    traffic={"schema_version":1,"fps":60,"attachments":[{"id":"color","width":1920,"height":1080,"samples":1,"logical_transfers":2,"format":"rgba8unorm"}]}
    test("bandwidth",traffic,0,{"bytes_per_frame":16588800,"bytes_per_second":995328000,"measured_dram_bytes_per_second":None})
    for fmt,w,h,s,n,expected in [
        ("rgba16Float",100,64,4,2,409600),
        ("depth32Float",10,20,1,1,800),
        ("r8unorm",13,17,1,0,0),
        ("rg16Float",4,8,2,3,768),
        ("rgba32Float",1,1,1,1,16)]:
        row={**traffic,"attachments":[{"id":"a","format":fmt,"width":w,"height":h,"samples":s,"logical_transfers":n}]}
        test("bandwidth",row,0,{"bytes_per_frame":expected})
    traffic["attachments"][0]["format"]="unknown"
    test("bandwidth",traffic,3,{"bytes_per_frame":None,"bytes_per_second":None})
print(f"PASS {checks} independent CLI ABI/traffic checks, including {len(types)} compiled host mirror layouts. Apple runtime NOT_RUN.")
