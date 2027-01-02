import csv,json,os,collections,itertools,numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

sample=[l.split('\t') for l in open('sample_genes.tsv').read().splitlines()]
g2a={g:a for g,a,_ in sample}
cv=collections.defaultdict(dict)
for line in open('clinvar_clean.tsv'):
    g,lab,pc=line.rstrip('\n').split('\t')
    if g in g2a: cv[g][pc]=int(lab)
rows=[]
for g,acc in g2a.items():
    amf,plf=f'cohort/am_{acc}.csv',f'cohort/pl_{acc}.json'
    if not(os.path.exists(amf) and os.path.exists(plf)): continue
    conf=json.load(open(plf)); pl=dict(zip(conf['residueNumber'],conf['confidenceScore']))
    am={r['protein_variant']:float(r['am_pathogenicity']) for r in csv.DictReader(open(amf))}
    for pc,yy in cv[g].items():
        if pc in am and int(pc[1:-1]) in pl:
            rows.append((yy,am[pc],pl[int(pc[1:-1])]))
y=np.array([r[0] for r in rows]); p=np.array([r[1] for r in rows]); q=np.array([r[2] for r in rows])/100
print(f"N={len(rows)}  pathogenic={y.mean():.4f}\n")

def fit(feat,out):
    x=((feat-feat.mean())/(feat.std()+1e-12)).reshape(-1,1)
    m=LogisticRegression(max_iter=1000).fit(x,out)
    pr=np.clip(m.predict_proba(x)[:,1],1e-12,1-1e-12)
    ll=-np.mean(out*np.log(pr)+(1-out)*np.log(1-pr))
    return ll, roc_auc_score(out,pr), 4+2*len(out)*ll

def base_ll(out):
    b=np.clip(out.mean(),1e-12,1-1e-12)
    return -np.mean(out*np.log(b)+(1-out)*np.log(1-b))

D_ENC={'|p-0.5|*2 (confidence)':np.abs(p-0.5)*2, 'p (raw pathogenicity)':p, '1-p (benignity)':1-p}
D_DEC={'pLDDT/100':q, 'CONSTANT (VIF=CONST)':np.ones(len(q))}
agree=((p>0.5).astype(int)==y).astype(int)
OUT={'E = benign (1-pathogenic)':1-y, 'E = AM agrees with ClinVar':agree}

TGT_AUC, TGT_LL, TGT_GAP = 0.8069, -0.0595, 0.001476
print(f"{'D_enc':24s}{'D_dec':22s}{'outcome':28s}{'AUC':>8s}{'dLL_lin':>10s}{'gap/obs':>10s}{'dAIC/1k':>9s}")
print("-"*111)
best=[]
for (en,ev),(dn,dv),(on,ov) in itertools.product(D_ENC.items(),D_DEC.items(),OUT.items()):
    D=ev*dv; b=base_ll(ov)
    ll_l,auc_l,aic_l=fit(D,ov); ll_q,_,aic_q=fit(D**2,ov)
    gap=(aic_l-aic_q)/(2*len(ov)); per1k=(aic_l-aic_q)/len(ov)*1000
    score=abs(auc_l-TGT_AUC)/TGT_AUC + abs((ll_l-b)-TGT_LL)/abs(TGT_LL) + abs(gap-TGT_GAP)/TGT_GAP
    best.append((score,en,dn,on,auc_l,ll_l-b,gap,per1k))
    print(f"{en:24s}{dn:22s}{on:28s}{auc_l:>8.4f}{ll_l-b:>10.4f}{gap:>10.6f}{per1k:>+9.2f}")
print("-"*111)
print(f"{'BRIEF (ClinVar row)':74s}{TGT_AUC:>8.4f}{TGT_LL:>10.4f}{TGT_GAP:>10.6f}{TGT_GAP*2000:>+9.2f}")
best.sort()
print(f"\nCLOSEST MATCH to the brief's fingerprint:")
for s,en,dn,on,a,l,g,k in best[:3]:
    print(f"  score={s:.3f}  D_enc={en}  D_dec={dn}  {on}")
    print(f"              AUC={a:.4f} (brief .8069)  dLL={l:+.4f} (brief -.0595)  gap/obs={g:.6f} (brief .001476)")
