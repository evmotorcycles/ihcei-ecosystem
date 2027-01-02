import csv,json,os,collections,numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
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
    am={r['protein_variant']:(float(r['am_pathogenicity']),r['am_class']) for r in csv.DictReader(open(amf))}
    for pc,yy in cv[g].items():
        if pc in am and int(pc[1:-1]) in pl:
            R.append((yy,am[pc][0],am[pc][1]))
y=np.array([r[0] for r in R]); p=np.array([r[1] for r in R]); cls=np.array([r[2] for r in R])

def fp(D,E,tag):
    x=((D-D.mean())/(D.std()+1e-12)).reshape(-1,1)
    m=LogisticRegression(max_iter=1000).fit(x,E)
    pr=np.clip(m.predict_proba(x)[:,1],1e-12,1-1e-12)
    ll=-np.mean(E*np.log(pr)+(1-E)*np.log(1-pr))
    b=np.clip(E.mean(),1e-12,1-1e-12); bll=-np.mean(E*np.log(b)+(1-E)*np.log(1-b))
    xq=((D**2-(D**2).mean())/((D**2).std()+1e-12)).reshape(-1,1)
    mq=LogisticRegression(max_iter=1000).fit(xq,E)
    prq=np.clip(mq.predict_proba(xq)[:,1],1e-12,1-1e-12)
    llq=-np.mean(E*np.log(prq)+(1-E)*np.log(1-prq))
    gap=llq*-1+ll  # ll_lin - ll_quad per obs, in logloss units
    print(f"  {tag:46s} N={len(E):6d} fail={1-E.mean():.4f}  AUC={roc_auc_score(E,pr):.4f}  dLL={ll-bll:+.4f}  gap/obs={2*(ll-llq):.6f}  dAIC/1k={2*(ll-llq)*2000:+.2f}")

print("TARGET (brief ClinVar row):                           N=59666 fail=0.0926  AUC=0.8069  dLL=-0.0595  gap/obs=0.001476  dAIC/1k=+2.95\n")
print("variant A - threshold 0.5, all variants:")
E=((p>0.5).astype(int)==y).astype(int); fp(np.abs(p-0.5)*2,E,"D_enc=|p-0.5|*2, D_dec=CONST")
print("\nvariant B - AlphaMissense am_class, Amb counted as a miss:")
pred=np.where(cls=='LPath',1,0); E=((pred==y)&(cls!='Amb')).astype(int); fp(np.abs(p-0.5)*2,E,"D_enc=|p-0.5|*2, D_dec=CONST")
print("\nvariant C - AlphaMissense am_class, Amb EXCLUDED from cohort:")
k=cls!='Amb'; pred=np.where(cls[k]=='LPath',1,0); E=(pred==y[k]).astype(int)
fp(np.abs(p[k]-0.5)*2,E,"D_enc=|p-0.5|*2, D_dec=CONST")
