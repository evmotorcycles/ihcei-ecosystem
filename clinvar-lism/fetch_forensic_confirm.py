import csv,json,os,collections,numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
sample=[l.split('\t') for l in open('sample_genes.tsv').read().splitlines()]
g2a={g:a for g,a,_ in sample}
cv=collections.defaultdict(dict)
for line in open('clinvar_clean.tsv'):
    g,lab,pc=line.rstrip('\n').split('\t')
    if g in g2a: cv[g][pc]=int(lab)
R=[]
for g,acc in g2a.items():
    amf,plf=f'cohort/am_{acc}.csv',f'cohort/pl_{acc}.json'
    if not(os.path.exists(amf) and os.path.exists(plf)): continue
    conf=json.load(open(plf)); pl=dict(zip(conf['residueNumber'],conf['confidenceScore']))
    am={r['protein_variant']:float(r['am_pathogenicity']) for r in csv.DictReader(open(amf))}
    for pc,yy in cv[g].items():
        if pc in am and int(pc[1:-1]) in pl: R.append((g,yy,am[pc]))
gene=np.array([r[0] for r in R]); y=np.array([r[1] for r in R]); p=np.array([r[2] for r in R])
D_enc=np.abs(p-0.5)*2; E=((p>0.5).astype(int)==y).astype(int)

def dev(feat,out,idx_tr=None,idx_te=None):
    x=((feat-feat.mean())/(feat.std()+1e-12)).reshape(-1,1)
    if idx_tr is None:
        m=LogisticRegression(max_iter=1000).fit(x,out)
        pr=np.clip(m.predict_proba(x)[:,1],1e-12,1-1e-12)
        return -2*np.sum(out*np.log(pr)+(1-out)*np.log(1-pr))
    m=LogisticRegression(max_iter=1000).fit(x[idx_tr],out[idx_tr])
    pr=np.clip(m.predict_proba(x[idx_te])[:,1],1e-12,1-1e-12)
    o=out[idx_te]
    return -2*np.sum(o*np.log(pr)+(1-o)*np.log(1-pr))

print("CHECK 1: with D_dec constant, is the two-hop fit identical to single-hop D_enc?")
for c in (1.0,0.73,0.5):
    D=D_enc*c
    a=(dev(D,E)+4)-(dev(D**2,E)+4)
    b=(dev(D_enc,E)+4)-(dev(D_enc**2,E)+4)
    print(f"  D_dec={c:<5} dAIC(two-hop)={a:9.4f}   dAIC(D_enc only)={b:9.4f}   identical={abs(a-b)<1e-6}")
print("  -> a constant second hop contributes NOTHING. The 'two-hop' product is single-hop.\n")

print("CHECK 2: does group-aware out-of-fold CV close the residual gap?")
ins=(dev(D_enc,E)-dev(D_enc**2,E))/(2*len(E))
gk=GroupKFold(n_splits=5); dl=dq=0
for tr,te in gk.split(D_enc,E,groups=gene):
    dl+=dev(D_enc,E,tr,te); dq+=dev(D_enc**2,E,tr,te)
oof=(dl-dq)/(2*len(E))
print(f"  in-sample   gap/obs = {ins:.6f}   -> dAIC/1k = {ins*2000:+.2f}")
print(f"  grouped OOF gap/obs = {oof:.6f}   -> dAIC/1k = {oof*2000:+.2f}")
print(f"  brief                = 0.001476   -> dAIC/1k = +2.95")
print(f"\n  residual factor vs brief: in-sample {ins/0.001476:.1f}x   grouped-OOF {oof/0.001476:.1f}x")
