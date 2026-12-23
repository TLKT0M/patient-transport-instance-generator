import json, os, sys, collections, statistics as st, itertools
B=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(B+"/generator"); sys.path.insert(0,B)
from generator.v4 import generate_instance
def L(e,i,t=False):
    r=f"{B}/data_v4/tuning" if t else f"{B}/data_v4"
    return json.load(open(f"{r}/experiment_{e}/instances/ex_{e}_instance_{i}.json"))
def C(e): return json.load(open(f"{B}/data_v4/experiment_{e}/config/config.json"))
es={e:C(e)["experiment_settings"] for e in range(1,97)}
key=lambda r:(r["release_time"],r["origin"],r["destination"],r["weight"],r["turn_factor"],r["skill"],r["priority"],r["isolated"],tuple(r["equipment"]),r["transport_weights"])
bad=collections.Counter()
for s in range(3):
    E=list(range(32*s+1,32*s+33))
    for i in range(1,11):
        I={e:L(e,i) for e in E}
        lay0=I[E[0]]["layout"]; fl0=I[E[0]]["fleet"]
        for e in E:
            if I[e]["layout"]!=lay0: bad["layout"]+=1
            if I[e]["fleet"]!=fl0: bad["fleet"]+=1
            if any(r["origin"]==r["destination"] for r in I[e]["requests"]): bad["selfroute"]+=1
        for a,b in itertools.combinations(E,2):
            sa,sb=es[a],es[b]
            diff={k for k in sa if sa[k]!=sb[k]}
            ra,rb=I[a]["requests"],I[b]["requests"]
            if diff<= {"with_fairness","with_nurse_penalty"}:
                if ra!=rb: bad["fair/pen not identical"]+=1
            if diff=={"requests_per_staff"}:
                lo,hi=(ra,rb) if sa["requests_per_staff"]<sb["requests_per_staff"] else (rb,ra)
                hk=collections.Counter(key(r) for r in hi)
                if any(hk[key(r)]==0 for r in lo): bad["load not subset"]+=1
            if diff=={"adhoc_time_name"}:
                if [key(r) for r in ra]!=[key(r) for r in rb]: bad["lead changes other attrs"]+=1
            if diff=={"transporter_distribution"}:
                if [(key(r),r["origin_start"]) for r in ra]!=[(key(r),r["origin_start"]) for r in rb]: bad["tw changes other attrs"]+=1
print("CRN violations:", dict(bad) or "none")
# reproducibility
cfg=C(57); x=generate_instance(cfg,1000*2+3)
print("reproducible:", x==L(57,3))
# tuning instances differ from the benchmark instances
print("Tuning != Benchmark:", all(L(e,i,True)["requests"]!=L(e,i)["requests"] for e in (25,57,89) for i in range(1,11)))
# distributions
for s,name in enumerate(["klein","mittel","gross"]):
    R=[];D=[];n=[];exp=[]
    for e in range(32*s+1,32*s+33):
        for i in range(1,11):
            I=L(e,i); R+=I["requests"]; n.append(len(I["requests"])); exp.append(es[e]["requests_per_staff"]*len(I["fleet"]))
    I=L(32*s+1,1); locs=[l for l in I["layout"]["locations"] if l["type"]!="hub"]; Dm=I["layout"]["distances"]
    ids=[l["id"] for l in locs]
    md=st.mean(Dm[a][b] for a in ids for b in ids if a!=b)
    w=[r["weight"] for r in R]; t=[r["turn_factor"] for r in R]
    tm=collections.Counter(r["transport_weights"] for r in R); eqc=collections.Counter(x for r in R for x in r["equipment"])
    print(name, "locs", collections.Counter(l["type"] for l in I["layout"]["locations"]), "mean distance %.1f"%md,
      "requests/instance %.1f (expected %.1f)"%(st.mean(n),st.mean(exp)),
      "weight [%d,%d] mean %.1f"%(min(w),max(w),st.mean(w)), "turn [%d,%d]"%(min(t),max(t)),
      "mode", {k:round(v/len(R),3) for k,v in tm.items()}, "equip", {k:round(v/len(R),3) for k,v in eqc.items()})
