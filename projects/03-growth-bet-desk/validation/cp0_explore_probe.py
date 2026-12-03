# CP0 feasibility probe on the EXPLORATORY split only. Scratch script; not part of the build.
# Copied into validation/ at CP0 so the reviewer can rerun the numbers in review/00-feasibility.md. Exploratory split only.
import csv, sys, math, random, statistics, collections, json
csv.field_size_limit(10**9)
f = sys.argv[1]
rows = list(csv.DictReader(open(f, newline='', encoding='utf-8')))
print("columns:", list(rows[0].keys()))
print("packages", len(rows), "tests", len({r['clickability_test_id'] for r in rows}))
def d(r): return r['created_at'][:10]
tests = collections.defaultdict(list)
for r in rows: tests[r['clickability_test_id']].append(r)
def in_win(t, lo, hi): return any(lo <= d(r) <= hi for r in t)
strict = {k for k,t in tests.items() if in_win(t,'2013-06-25','2014-01-10')}
buf = {k for k,t in tests.items() if in_win(t,'2013-06-24','2014-01-11')}
mixed = {k for k,t in tests.items() if in_win(t,'2013-06-25','2014-01-10') and not all('2013-06-25'<=d(r)<='2014-01-10' for r in t)}
print("erratum strict window drops tests:", len(strict), "buffered +-1d:", len(buf), "tests straddling window edge:", len(mixed))
print("created_at range", min(d(r) for r in rows), max(d(r) for r in rows), "sample", rows[0]['created_at'])
keep = {k:t for k,t in tests.items() if k not in buf}
print("tests kept", len(keep), "packages kept", sum(len(t) for t in keep.values()))
imp = sorted(int(r['impressions']) for t in keep.values() for r in t)
clk = sorted(int(r['clicks']) for t in keep.values() for r in t)
ctr = sorted(int(r['clicks'])/int(r['impressions']) for t in keep.values() for r in t if int(r['impressions'])>0)
q=lambda a,p:a[int(p*(len(a)-1))]
print("kept: impressions median %d p10 %d p90 %d; clicks median %d p10 %d; CTR median %.4f IQR %.4f-%.4f" % (q(imp,.5),q(imp,.1),q(imp,.9),q(clk,.5),q(clk,.1),q(ctr,.5),q(ctr,.25),q(ctr,.75)))
# same-image, different-headline pairs
pairs=[]
for k,t in keep.items():
    for i in range(len(t)):
        for j in range(i+1,len(t)):
            a,b=t[i],t[j]
            if a['eyecatcher_id'] and a['eyecatcher_id']==b['eyecatcher_id'] and a['headline'].strip()!=b['headline'].strip():
                pairs.append((k,a,b))
print("same-image diff-headline pairs (kept tests):", len(pairs), "from tests:", len({p[0] for p in pairs}))
rng=random.Random(20261118)
one={}
for k,a,b in pairs: one.setdefault(k,[]).append((a,b))
one=[rng.choice(v) for k,v in sorted(one.items())]
print("one pair per test:", len(one))
def lbeta(a,b): return math.lgamma(a)+math.lgamma(b)-math.lgamma(a+b)
def p_b_gt_a(ca,na,cb,nb):
    aA,bA,aB,bB=1+ca,1+na-ca,1+cb,1+nb-cb
    s=0.0
    for i in range(aB):
        s+=math.exp(lbeta(aA+i,bA+bB)-math.log(bB+i)-lbeta(1+i,bB)-lbeta(aA,bA))
    return s
def hyper(N,K,n,rng):
    k=0
    for _ in range(n):
        if rng.random()*N < K: k+=1; K-=1
        N-=1
    return k
out={}
for n in (100,300,1000):
    elig=[(a,b) for a,b in one if int(a['impressions'])-n>=1500 and int(b['impressions'])-n>=1500]
    dec99=dec95=0; sc=[]
    r2=random.Random(n)
    for a,b in elig:
        Na,Ka,Nb,Kb=int(a['impressions']),int(a['clicks']),int(b['impressions']),int(b['clicks'])
        ka=hyper(Na,Ka,n,r2); kb=hyper(Nb,Kb,n,r2); sc.append(ka); sc.append(kb)
        p=p_b_gt_a(Ka-ka,Na-n,Kb-kb,Nb-n)
        if p>=.99 or p<=.01: dec99+=1
        if p>=.95 or p<=.05: dec95+=1
    sc.sort()
    out[n]=dict(eligible=len(elig), decisive99=dec99, no_clear99=len(elig)-dec99, decisive95=dec95, no_clear95=len(elig)-dec95,
                sample_clicks_per_arm_median=q(sc,.5), p10=q(sc,.1), p90=q(sc,.9))
print(json.dumps(out,indent=1))
