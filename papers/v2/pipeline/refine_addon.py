"""Add-on: timing half-time (month at which full elimination falls to half its month-1 value) with cluster bootstrap,
interaction magnitude bands, and the conditions flagged by between-chunk consensus. Raw data only."""
import json, numpy as np, pandas as pd
D="/workspace/oroboro-prevention-sim/data/"; O="/workspace/study-writeup/v2/pipeline/out/"
CAN=["Prostate","ER+ Breast","Lung","Melanoma","Colorectal"]
rng=np.random.default_rng(20261124); B=2000; BOOT=rng.integers(0,500,size=(B,500))
T=pd.read_csv(D+"raw_03_timing.csv",usecols=["cancer","k","condition","start_month","overt","dorm_alive"])
T["elim"]=((T.overt==0)&(T.dorm_alive==0)).astype(float); T["c"]=pd.Categorical(T.cancer,CAN).codes
out={"timing_half_time":[]}
for pre in ["bundle_moderate@","valuation_threshold=0.80@","organ_perm_scale=0.4@","shed_mult=0.25@","dorm_clear_mult=20@"]:
    g=T[T.condition.str.startswith(pre)]; ts=sorted(g.start_month.unique())
    M=np.stack([np.nanmean((lambda a:(a.__setitem__((gg.k.values,gg.c.values),gg.elim.values),a)[1])(np.full((500,5),np.nan)),axis=1) for t in ts for gg in [g[g.start_month==t]]])  # [t,500]
    def half(idx):
        p=M[:,idx].mean(axis=1); target=p[0]/2
        for j in range(len(ts)-1):
            if (p[j]-target)*(p[j+1]-target)<=0 and p[j]!=p[j+1]:
                return ts[j]+(target-p[j])/(p[j+1]-p[j])*(ts[j+1]-ts[j])
        return np.nan
    est=half(np.arange(500)); bs=np.array([half(BOOT[i]) for i in range(B)]); bs=bs[np.isfinite(bs)]
    out["timing_half_time"].append({"series":pre.rstrip("@"),"p_month1":float(M[0].mean()),"half_time_months":float(est),
        "boot95":[float(np.percentile(bs,2.5)),float(np.percentile(bs,97.5))]})
IN=pd.read_csv(O+"interactions_bootstrap.csv")
out["interactions_bands"]={"within_10pct_of_1":int(((IN.dorm_ratio>0.9)&(IN.dorm_ratio<1.1)).sum()),
  "within_20pct_of_1":int(((IN.dorm_ratio>0.8)&(IN.dorm_ratio<1.2)).sum()),"n":int(len(IN)),
  "below_0.8":int((IN.dorm_ratio<=0.8).sum()),"above_1.2":int((IN.dorm_ratio>=1.2).sum()),
  "min":IN.loc[IN.dorm_ratio.idxmin(),["cond","dorm_ratio"]].tolist(),"max":IN.loc[IN.dorm_ratio.idxmax(),["cond","dorm_ratio"]].tolist()}
C=pd.read_csv(O+"condition_estimates_recombined.csv")
f=C[(C.p_overt>0)&(C.p_overt<1)&(C.chi2_anyovert>21.666)]
out["overt_consensus_flagged_99"]=f[["cond","p_overt","chi2_anyovert"]].round(4).values.tolist()
f2=C[(C.p_elim>0)&(C.p_elim<1)&(C.chi2_elim>16.919)]
out["elim_consensus_flagged_95"]=f2[["cond","p_elim","chi2_elim"]].round(4).values.tolist()
G=pd.read_csv(O+"salience_gate.csv"); out["gate_buffer_examples"]=G[G.status=="BUFFER"].sort_values("score")[["cond","novelty","score"]].round(3).head(8).values.tolist()
out["gate_buffer_novelty_max"]=float(G[G.status=="BUFFER"].novelty.max()); out["gate_commit_novelty_min"]=float(G[G.status=="COMMIT"].novelty.min())
json.dump(out,open(O+"refinement_addon.json","w"),indent=1,default=str); print(json.dumps(out,indent=1,default=str))
