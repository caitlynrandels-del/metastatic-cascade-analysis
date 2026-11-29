#!/usr/bin/env python3
"""Refinement pass over the 1,210,000 per-run records of the parameter-sweep study.

Uses ONLY the raw per-run CSVs in /workspace/oroboro-prevention-sim/data/raw_*.csv.
Mechanisms applied (deterministic ports; no random numbers except the seeded bootstrap):
  * Levy weighting          - recompute every run's event-weight tally (1/7/2/14/4) from its event counts.
  * State reduction         - each run reduced to a 5-number state (elim, any_overt, dorm, overt, any_dorm).
  * Chunking                - each condition decomposed into 10 chunks (seed index k mod 10; 50 seeds x 5
                              tumour configurations each), processed independently into sufficient statistics,
                              then recombined by summation.  This replaces the relay stub
                              (oroboro-core.js processIndependent: delta = Math.random()*0.1; recombine:
                              coherent = every delta < 0.2) with real computation: delta = |recombined - whole|.
  * Delta reconciliation    - recombined estimates vs whole-condition estimates vs the earlier summary files.
  * Mesh consensus          - census / ledger / colony-record agreement per run, plus between-chunk agreement
                              (chi-square homogeneity, df=9) per condition.
  * Oasis salience gate     - oasis_core.salience_score (the real Bridge code), commit >= 0.65, buffer >= 0.325.
Statistical refinement: cluster bootstrap over seed index k (B=2000, seed 20261124), logistic switch-point
estimation with bootstrap CIs, timing-decay fits, Bliss-type interaction ratios with bootstrap CIs, convergence.
"""
import json, math, sys
import numpy as np, pandas as pd
D = "/workspace/oroboro-prevention-sim/data/"; O = "/workspace/study-writeup/v2/pipeline/out/"
sys.path.insert(0, "/workspace/oasis-build/SkyAriOasis/Bridge")
import oasis_core as oc
CFG = oc.load_config()
LEV = ["shed_mult","circ_clear_mult","dorm_clear_mult","dorm_maintenance","organ_perm_scale","pref_perm_scale","valuation_threshold","colonization_barrier"]
NEU = dict(shed_mult=1.0,circ_clear_mult=1.0,dorm_clear_mult=1.0,dorm_maintenance=0.0,organ_perm_scale=1.0,pref_perm_scale=1.0,valuation_threshold=0.65,colonization_barrier=0.0)
CAN = ["Prostate","ER+ Breast","Lung","Melanoma","Colorectal"]
FILES = ["raw_00_baseline","raw_01_single_lever","raw_02_fine_tipping","raw_03_timing","raw_04_pairs","raw_05_triples","raw_06_quads_and_all"]
USE = ["cancer","k","experiment","condition","shed","cleared","lost_failed_seeding","circ_alive","dorm_alive","overt","overt_preferred","overt_other","levy","ev_clear","ev_detach","ev_fail","ev_colonize","ev_exit","census_ok","levy_ok","consensus_ok","start_month"]+LEV
LOG = {}
rng = np.random.default_rng(20261124); B = 2000

# ---------------- load + run-level checks (Levy weighting, census, mesh consensus) ----------------
parts = []
chk = dict(runs=0, levy_mismatch=0, census_mismatch=0, colony_record_mismatch=0, flag_false=0)
for f in FILES:
    r = pd.read_csv(D+f+".csv", usecols=USE)
    lev = r.ev_clear*1 + r.ev_detach*7 + r.ev_fail*2 + r.ev_colonize*14 + r.ev_exit*4
    chk["runs"] += len(r)
    chk["levy_mismatch"] += int((lev - r.levy).abs().gt(1e-9).sum())
    chk["census_mismatch"] += int((r.shed != r.cleared + r.lost_failed_seeding + r.circ_alive + r.dorm_alive + r.overt).sum())
    chk["colony_record_mismatch"] += int(((r.overt != r.overt_preferred + r.overt_other) | (r.overt != r.ev_colonize)).sum())
    chk["flag_false"] += int((~(r.census_ok & r.levy_ok & r.consensus_ok)).sum())
    if f == FILES[0]:
        LOG["levy_vs_shed_corr_baseline"] = float(np.corrcoef(r.levy, r.shed)[0,1])
        LOG["levy_vs_dorm_corr_baseline"] = float(np.corrcoef(r.levy, r.dorm_alive)[0,1])
        LOG["levy_vs_overt_corr_baseline"] = float(np.corrcoef(r.levy, r.overt)[0,1])
    # state reduction
    s = pd.DataFrame({"experiment": r.experiment.astype("category"), "condition": r.condition.astype("category"),
        "cancer": pd.Categorical(r.cancer, CAN).codes.astype(np.int8), "k": r.k.astype(np.int16),
        "elim": ((r.overt==0)&(r.dorm_alive==0)).astype(np.int8), "anyovert": (r.overt>0).astype(np.int8),
        "dorm": r.dorm_alive.astype(np.int16), "overt": r.overt.astype(np.int8), "anydorm": (r.dorm_alive>0).astype(np.int8),
        "pref": r.overt_preferred.astype(np.int8), "start": r.start_month.fillna(1).astype(np.int16)})
    for l in LEV: s[l] = r[l].astype(np.float32)
    parts.append(s); del r
R = pd.concat(parts, ignore_index=True); del parts
R["experiment"] = R.experiment.astype(str); R["condition"] = R.condition.astype(str)
R["cond"] = R.experiment + "|" + R.condition
LOG["run_checks"] = chk
LOG["n_conditions"] = int(R.cond.nunique())
print(chk, LOG["n_conditions"])

# ---------------- chunking: decompose / process independently / recombine ----------------
R["chunk"] = (R.k % 10).astype(np.int8)
def process_independent(g):   # sufficient statistics of one chunk (deterministic)
    return pd.Series({"n": len(g), "elim": g.elim.sum(), "anyovert": g.anyovert.sum(), "anydorm": g.anydorm.sum(),
                      "dorm": g.dorm.sum(), "dorm2": (g.dorm.astype(np.int64)**2).sum(), "overt": g.overt.sum()})
agg = R.groupby(["cond","chunk"]).agg(n=("elim","size"), elim=("elim","sum"), anyovert=("anyovert","sum"),
        anydorm=("anydorm","sum"), dorm=("dorm","sum"), overt=("overt","sum")).reset_index()
rec = agg.groupby("cond")[["n","elim","anyovert","anydorm","dorm","overt"]].sum()     # recombine
rec["p_elim"] = rec.elim/rec.n; rec["p_overt"] = rec.anyovert/rec.n; rec["dorm_mean"] = rec.dorm/rec.n; rec["overt_mean"] = rec.overt/rec.n
whole = R.groupby("cond").agg(p_elim=("elim","mean"), p_overt=("anyovert","mean"), dorm_mean=("dorm","mean"), overt_mean=("overt","mean"))
LOG["delta_recombined_vs_whole_max"] = float((rec[["p_elim","p_overt","dorm_mean","overt_mean"]] - whole).abs().max().max())
# vs earlier summary files
prev = pd.read_csv(D+"COMBINED_all_condition_summaries.csv")
prev["cond"] = prev.experiment + "|" + prev.condition
m = prev.set_index("cond").join(rec.add_suffix("_new"), how="inner")
LOG["conditions_matched_to_previous_summary"] = int(len(m))
LOG["delta_vs_previous_summary_max"] = {
    "p_eliminated": float((m.p_eliminated - m.p_elim_new).abs().max()),
    "p_overt_any": float((m.p_overt_any - m.p_overt_new).abs().max()),
    "dorm_alive_mean": float((m.dorm_alive_mean - m.dorm_mean_new).abs().max()),
    "overt_mean": float((m.overt_mean - m.overt_mean_new).abs().max())}

# ---------------- mesh consensus across chunks (chi-square homogeneity, df = 9) ----------------
CRIT95, CRIT99, CRIT999 = 16.919, 21.666, 27.877
mc = []
for cond, g in agg.groupby("cond"):
    N = g.n.sum(); row = {"cond": cond, "n": int(N)}
    for key in ["elim","anyovert","anydorm"]:
        p = g[key].sum()/N
        if 0 < p < 1:
            stat = float((((g[key] - g.n*p)**2)/(g.n*p*(1-p))).sum())
            ph = g[key]/g.n; se = math.sqrt(p*(1-p)/(g.n.mean()))
            frac_in = float((np.abs(ph - p) <= 1.96*se).mean())
        else:
            stat, frac_in = 0.0, 1.0
        row[f"chi2_{key}"] = stat; row[f"chunks_within_{key}"] = frac_in
    mc.append(row)
MC = pd.DataFrame(mc).set_index("cond")
testable = (rec.p_elim > 0) & (rec.p_elim < 1)
LOG["consensus_elim"] = {"testable_conditions": int(testable.sum()),
    "exceed_95": int((MC.chi2_elim[testable] > CRIT95).sum()), "exceed_99": int((MC.chi2_elim[testable] > CRIT99).sum()),
    "exceed_999": int((MC.chi2_elim[testable] > CRIT999).sum()),
    "expected_at_95_if_homogeneous": round(0.05*testable.sum(), 1)}
t2 = (rec.p_overt > 0) & (rec.p_overt < 1)
LOG["consensus_overt"] = {"testable_conditions": int(t2.sum()), "exceed_95": int((MC.chi2_anyovert[t2] > CRIT95).sum()),
    "exceed_99": int((MC.chi2_anyovert[t2] > CRIT99).sum()), "expected_at_95_if_homogeneous": round(0.05*t2.sum(), 1)}

# ---------------- convergence (running estimate as seeds accumulate) ----------------
conv = []
for cond, g in R.groupby("cond"):
    gs = g.sort_values("k"); e = gs.elim.values; n = len(e)
    p_full = e.mean(); p_80 = e[: int(0.8*n)].mean(); p_half_a = e[: n//2].mean(); p_half_b = e[n//2:].mean()
    hw = 1.96*math.sqrt(max(p_full*(1-p_full), 1e-12)/n)
    conv.append({"cond": cond, "p": p_full, "abs_change_last20pct": abs(p_full - p_80), "split_half_diff": abs(p_half_a - p_half_b), "ci_halfwidth": hw})
CV = pd.DataFrame(conv).set_index("cond")
LOG["convergence"] = {"max_abs_change_last_20pct_of_seeds": float(CV.abs_change_last20pct.max()),
    "median_abs_change_last_20pct": float(CV.abs_change_last20pct.median()),
    "max_split_half_diff": float(CV.split_half_diff.max()), "max_ci_halfwidth": float(CV.ci_halfwidth.max()),
    "conditions_split_half_diff_gt_0.05": int((CV.split_half_diff > 0.05).sum())}

# ---------------- matrices for cluster bootstrap over k ----------------
def setting_key(row): return tuple(round(float(row[l]), 4) for l in LEV)
R["key"] = list(zip(*[R[l].astype(np.float64).round(4).tolist() for l in LEV]))
NOT_TIMING = R[R.experiment != "03_timing"]
U = NOT_TIMING.drop_duplicates(subset=["key","cancer","k"])
def mat(g, col):  # 500 x 5 array indexed [k, cancer]
    a = np.full((500,5), np.nan); a[g.k.values, g.cancer.values] = g[col].values; return a
groups = {key: g for key, g in U.groupby("key")}
base_key = tuple(round(NEU[l], 4) for l in LEV)
BOOT = rng.integers(0, 500, size=(B, 500))  # shared resample of seed index k (paired across conditions)
def boot_mean(a):  # a: 500x5 -> bootstrap distribution of pooled mean
    rowmeans = np.nanmean(a, axis=1); return rowmeans[BOOT].mean(axis=1)
def ci(x): return [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))]

# baseline key quantities with bootstrap CIs
bg = groups[base_key]
LOG["baseline"] = {}
for col, nm in [("elim","p_elim"),("anyovert","p_overt"),("dorm","dorm_mean"),("overt","overt_mean")]:
    a = mat(bg, col); LOG["baseline"][nm] = {"est": float(np.nanmean(a)), "boot95": ci(boot_mean(a))}
pref = bg.pref.sum()/max(bg.overt.sum(),1); LOG["baseline"]["pref_share"] = float(pref)
LOG["baseline_per_cancer"] = {}
for ci_, c in enumerate(CAN):
    a = mat(bg, "anyovert")[:, ci_]; d = mat(bg, "dorm")[:, ci_]
    bo = a[BOOT].mean(axis=1); bd = d[BOOT].mean(axis=1)
    LOG["baseline_per_cancer"][c] = {"p_overt": float(a.mean()), "p_overt_boot95": ci(bo), "dorm_mean": float(d.mean()), "dorm_boot95": ci(bd)}

# ---------------- logistic switch-point estimation ----------------
def logit_fit(x, succ, n, iters=60):
    X = np.column_stack([np.ones_like(x), x]); b = np.zeros(2)
    for _ in range(iters):
        eta = np.clip(X@b, -30, 30); p = 1/(1+np.exp(-eta)); W = n*p*(1-p) + 1e-9
        z = eta + (succ - n*p)/W
        b_new = np.linalg.solve(X.T@(W[:,None]*X) + 1e-9*np.eye(2), X.T@(W*z))
        if np.max(np.abs(b_new-b)) < 1e-10: b = b_new; break
        b = b_new
    return b
def sweep(lever, logx, cancer=None, exclude_zero=True):
    pts = []
    for key, g in groups.items():
        diff = [l for l, v in zip(LEV, key) if abs(v - round(NEU[l], 4)) > 1e-9]
        if key == base_key or (len(diff) == 1 and diff[0] == lever):
            xv = key[LEV.index(lever)]
            if exclude_zero and logx and xv <= 0: continue
            pts.append((xv, mat(g, "elim")))
    pts.sort(key=lambda t: t[0])
    xs = np.array([p[0] for p in pts]); X = np.log10(xs) if logx else xs
    mats = [p[1] if cancer is None else p[1][:, [CAN.index(cancer)]] for p in pts]
    def fit_from(idx):
        succ = np.array([np.nansum(mm[idx]) for mm in mats]); n = np.array([np.sum(~np.isnan(mm[idx])) for mm in mats], float)
        b = logit_fit(X, succ, n); return b, succ/n
    b, obs = fit_from(np.arange(500))
    def xq(bb, q):
        if abs(bb[1]) < 1e-12: return np.nan
        v = (math.log(q/(1-q)) - bb[0])/bb[1]; return 10**v if logx else v
    pred = 1/(1+np.exp(-(b[0]+b[1]*X)))
    bs50, bs90 = [], []
    for i in range(B):
        bb, _ = fit_from(BOOT[i]); bs50.append(xq(bb, .5)); bs90.append(xq(bb, .9))
    # empirical (linear interpolation) crossing for comparison
    def interp(q):
        for j in range(len(xs)-1):
            a0, a1 = obs[j], obs[j+1]
            if (a0-q)*(a1-q) <= 0 and a0 != a1:
                t = (q-a0)/(a1-a0); return float(xs[j] + t*(xs[j+1]-xs[j]))
        return None
    return {"lever": lever, "cancer": cancer or "pooled", "x": xs.tolist(), "observed": obs.tolist(), "fitted": pred.tolist(),
            "max_abs_residual": float(np.max(np.abs(pred-obs))), "x50": xq(b, .5), "x50_boot95": ci(np.array(bs50)),
            "x90": xq(b, .9), "x90_boot95": ci(np.array(bs90)), "x50_interp": interp(.5), "x90_interp": interp(.9)}
SW = []
for lever, logx in [("valuation_threshold", False), ("organ_perm_scale", True), ("shed_mult", True), ("dorm_clear_mult", True)]:
    SW.append(sweep(lever, logx))
    for c in CAN: SW.append(sweep(lever, logx, c))
LOG["switch_points"] = [{k: v for k, v in s.items() if k not in ("x","observed","fitted")} for s in SW]
json.dump(SW, open(O+"switch_point_fits.json","w"), indent=1)

# ---------------- timing decay ----------------
T = R[R.experiment == "03_timing"]
TD = []
for prefix in ["bundle_moderate@", "valuation_threshold=0.80@", "organ_perm_scale=0.4@", "shed_mult=0.25@", "dorm_clear_mult=20@"]:
    tg = T[T.condition.str.startswith(prefix)]
    if tg.empty: continue
    pts = sorted([(int(g.start.iloc[0]), mat(g, "elim")) for _, g in tg.groupby("condition")])
    t = np.array([p[0] for p in pts], float)
    def fit_from(idx):
        succ = np.array([np.nansum(p[1][idx]) for p in pts]); n = np.array([np.sum(~np.isnan(p[1][idx])) for p in pts], float)
        return logit_fit(t, succ, n), succ/n
    b, obs = fit_from(np.arange(500)); pred = 1/(1+np.exp(-(b[0]+b[1]*t)))
    t50s, hl = [], []
    for i in range(B):
        bb, _ = fit_from(BOOT[i]); t50s.append(-bb[0]/bb[1] if bb[1] != 0 else np.nan)
    # loss per year of delay near t50 (slope of logistic at midpoint = b1/4 per month)
    TD.append({"series": prefix.rstrip("@"), "start_months": t.tolist(), "observed": obs.tolist(), "fitted": pred.tolist(),
               "t50_months": float(-b[0]/b[1]), "t50_boot95": ci(np.array(t50s)), "slope_per_month_at_t50": float(b[1]/4),
               "max_abs_residual": float(np.max(np.abs(pred-obs)))})
LOG["timing"] = [{k: v for k, v in s.items() if k not in ("fitted",)} for s in TD]

# ---------------- interactions (Bliss-type ratios on dormant mean and overt mean) ----------------
single = {}
for key, g in groups.items():
    diff = [l for l, v in zip(LEV, key) if abs(v - round(NEU[l], 4)) > 1e-9]
    if len(diff) == 1: single[(diff[0], key[LEV.index(diff[0])])] = g
D0 = mat(bg, "dorm"); O0 = mat(bg, "overt")
inter = []
for cond, g in R[R.experiment == "04_pairs"].groupby("cond"):
    key = g.key.iloc[0]; diff = [l for l, v in zip(LEV, key) if abs(v - round(NEU[l], 4)) > 1e-9]
    if len(diff) != 2: continue
    a, b_ = [(l, key[LEV.index(l)]) for l in diff]
    if a not in single or b_ not in single: continue
    row = {"cond": cond.split("|")[1], "A": f"{a[0]}={a[1]}", "B": f"{b_[0]}={b_[1]}"}
    for col, base in [("dorm", D0), ("overt", O0)]:
        AB = mat(g, col); A = mat(single[a], col); Bm = mat(single[b_], col)
        def ratio(idx):
            m0 = np.nanmean(base[idx]); mA = np.nanmean(A[idx]); mB = np.nanmean(Bm[idx]); mAB = np.nanmean(AB[idx])
            exp_ = mA*mB/m0 if m0 > 0 else np.nan
            return mAB/exp_ if exp_ and exp_ > 0 else np.nan
        r0 = ratio(np.arange(500)); bs = np.array([ratio(BOOT[i]) for i in range(B)]); bs = bs[np.isfinite(bs)]
        row[f"{col}_ratio"] = r0; row[f"{col}_lo"], row[f"{col}_hi"] = (ci(bs) if len(bs) > 0.9*B else [np.nan, np.nan])
        row[f"{col}_obs"] = float(np.nanmean(AB)); row[f"{col}_expected"] = float(np.nanmean(A)*np.nanmean(Bm)/np.nanmean(base))
    inter.append(row)
IN = pd.DataFrame(inter); IN.to_csv(O+"interactions_bootstrap.csv", index=False)
v = IN.dropna(subset=["dorm_lo"])
LOG["interactions_dorm"] = {"pairs_evaluated": int(len(IN)), "with_ci": int(len(v)), "median_ratio": float(v.dorm_ratio.median()),
    "sub_multiplicative_CI_below_1": int((v.dorm_hi < 1).sum()), "super_multiplicative_CI_above_1": int((v.dorm_lo > 1).sum()),
    "consistent_with_1": int(((v.dorm_lo <= 1) & (v.dorm_hi >= 1)).sum())}
LOG["interactions_named"] = IN[IN.A.str.contains("organ_perm|valuation|circ") & IN.B.str.contains("organ_perm|valuation|circ|pref")][
    ["cond","dorm_ratio","dorm_lo","dorm_hi","dorm_obs","dorm_expected"]].round(4).to_dict("records")

# ---------------- Oasis salience gate over every condition's finding ----------------
base_p = rec.loc["00_baseline|baseline"]; gate = []
thr = CFG["valuation_threshold"]; buf = thr*CFG["buffer_ratio"]
for cond, r in rec.iterrows():
    novelty = min(1.0, abs(r.dorm_mean - base_p.dorm_mean)/base_p.dorm_mean)          # relative effect on dormant pool
    tension = CFG["reasoning"]["default_tension"]                                       # Oasis default (0.5), not derived
    coherence = float(MC.loc[cond, "chunks_within_elim"]) if cond in MC.index else 1.0  # chunk consensus
    resonance = max(0.0, 1 - CV.loc[cond, "ci_halfwidth"]/0.05)                         # precision of estimate
    s = oc.salience_score(CFG, novelty, tension, coherence, resonance)
    status = "COMMIT" if s + 1e-9 >= thr else ("BUFFER" if s + 1e-9 >= buf else "RECYCLE")
    gate.append({"cond": cond, "novelty": novelty, "tension": tension, "coherence": coherence, "resonance": resonance, "score": s, "status": status})
G = pd.DataFrame(gate); G.to_csv(O+"salience_gate.csv", index=False)
LOG["salience_gate"] = G.status.value_counts().to_dict()
LOG["salience_gate_note"] = "Feature mapping chosen by the analyst; the gate filters conditions by effect size, chunk consensus and precision. It adds no information beyond those statistics."

rec.join(MC.drop(columns="n")).join(CV[["abs_change_last20pct","split_half_diff","ci_halfwidth"]]).to_csv(O+"condition_estimates_recombined.csv")
json.dump(LOG, open(O+"refinement_log.json","w"), indent=1, default=float)
print(json.dumps(LOG, indent=1, default=float)[:6000])
