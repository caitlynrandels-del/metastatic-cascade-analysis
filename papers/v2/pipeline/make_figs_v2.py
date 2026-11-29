import json, numpy as np, pandas as pd, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
O="/workspace/study-writeup/v2/pipeline/out/"; F="/workspace/study-writeup/v2/"
SW=json.load(open(O+"switch_point_fits.json")); L=json.load(open(O+"refinement_log.json")); A=json.load(open(O+"refinement_addon.json"))
NICE={"valuation_threshold":"Establishment threshold","organ_perm_scale":"Global organ permissiveness (×)","shed_mult":"Shedding rate (×)","dorm_clear_mult":"Dormant-cell clearance (×)"}
fig,ax=plt.subplots(1,4,figsize=(15,3.6))
for a,lv in zip(ax,NICE):
    s=[x for x in SW if x["lever"]==lv and x["cancer"]=="pooled"][0]
    x=np.array(s["x"]); a.plot(x,s["observed"],"o",color="k",ms=4,label="observed (2,500 runs/point)")
    xs=np.linspace(x.min(),x.max(),400) if lv=="valuation_threshold" else np.logspace(np.log10(x.min()),np.log10(x.max()),400)
    # refit curve from x50/x90
    import math
    if lv=="valuation_threshold": X=xs; x50,x90=s["x50"],s["x90"]
    else: X=np.log10(xs); x50,x90=math.log10(s["x50"]),math.log10(s["x90"])
    b1=math.log(9)/(x90-x50); b0=-b1*x50; a.plot(xs,1/(1+np.exp(-(b0+b1*X))),"-",color="#2c5f8a",label="logistic fit")
    for q,c in [("x50","#c0392b"),("x90","#e67e22")]:
        a.axvspan(*s[q+"_boot95"],color=c,alpha=0.35); a.axvline(s[q],color=c,lw=1)
    if lv!="valuation_threshold": a.set_xscale("log")
    a.set_title(NICE[lv],fontsize=9); a.set_ylim(-0.03,1.03); a.grid(alpha=.3); a.set_ylabel("full-elimination fraction",fontsize=8)
ax[0].legend(fontsize=7,loc="upper left")
plt.tight_layout(); plt.savefig(F+"figA_switch_points.png",dpi=160); plt.close()
# per-configuration x90
CAN=["Prostate","ER+ Breast","Lung","Melanoma","Colorectal"]
fig,ax=plt.subplots(1,4,figsize=(15,3.2))
for a,lv in zip(ax,NICE):
    rows=[[x for x in SW if x["lever"]==lv and x["cancer"]==c][0] for c in CAN]
    for i,r in enumerate(rows):
        a.errorbar(r["x50"],i,xerr=[[r["x50"]-r["x50_boot95"][0]],[r["x50_boot95"][1]-r["x50"]]],fmt="o",color="#c0392b",capsize=3,label="50% point" if i==0 else None)
        a.errorbar(r["x90"],i,xerr=[[r["x90"]-r["x90_boot95"][0]],[r["x90_boot95"][1]-r["x90"]]],fmt="s",color="#e67e22",capsize=3,label="90% point" if i==0 else None)
    a.set_yticks(range(5)); a.set_yticklabels([c+"-like" for c in CAN],fontsize=8); a.set_title(NICE[lv],fontsize=9); a.grid(alpha=.3)
    if lv in ("shed_mult","dorm_clear_mult"): a.set_xscale("log")
ax[0].legend(fontsize=7)
plt.tight_layout(); plt.savefig(F+"figB_switch_points_by_configuration.png",dpi=160); plt.close()
# timing
fig,a=plt.subplots(figsize=(7.5,3.8))
lab={"bundle_moderate":"moderate six-parameter bundle","valuation_threshold=0.80":"threshold 0.80","organ_perm_scale=0.4":"organ permissiveness ×0.4","shed_mult=0.25":"shedding ×0.25","dorm_clear_mult=20":"dormant-cell clearance ×20"}
ht={h["series"]:h for h in A["timing_half_time"]}
for t in L["timing"]:
    h=ht[t["series"]]; a.plot(t["start_months"],t["observed"],"o-",label=f'{lab[t["series"]]} (half-time {h["half_time_months"]:.0f} mo)')
a.set_xlabel("onset month of perturbation"); a.set_ylabel("full-elimination fraction"); a.grid(alpha=.3); a.legend(fontsize=7)
plt.tight_layout(); plt.savefig(F+"figC_timing.png",dpi=160); plt.close()
# interactions
IN=pd.read_csv(O+"interactions_bootstrap.csv").sort_values("dorm_ratio").reset_index(drop=True)
fig,a=plt.subplots(figsize=(7.5,3.8))
col=np.where(IN.dorm_hi<1,"#2c5f8a",np.where(IN.dorm_lo>1,"#c0392b","#999999"))
a.errorbar(range(len(IN)),IN.dorm_ratio,yerr=[IN.dorm_ratio-IN.dorm_lo,IN.dorm_hi-IN.dorm_ratio],fmt="none",ecolor=col,alpha=.8)
a.scatter(range(len(IN)),IN.dorm_ratio,c=col,s=10); a.axhline(1,color="k",lw=.8); a.axhspan(0.9,1.1,color="#dddddd",alpha=.5)
a.set_yscale("log"); a.set_xlabel("parameter pair (sorted)"); a.set_ylabel("observed / independent-action expectation\n(dormant pool, log scale)",fontsize=8); a.grid(alpha=.3)
plt.tight_layout(); plt.savefig(F+"figD_interactions.png",dpi=160); plt.close()
print("ok")
