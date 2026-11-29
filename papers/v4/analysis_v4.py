"""Analysis + figures for the v4 manuscript. All quantities are computed from the data files (no hand-typed results).
Imports of this module give a dict F of facts used by build_v4.py; running it regenerates figures/."""
import json, math, os, glob
import numpy as np, pandas as pd
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

R = '/workspace/oroboro-datagrounded-sim/'
D = R + 'data/'
H = '/workspace/oroboro-prevention-sim/data/'
OUT = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(OUT, 'figures'); os.makedirs(FIG, exist_ok=True)

TYPES = ['Prostate', 'ER+ Breast', 'Lung', 'Melanoma', 'Colorectal']
TYPE_LONG = {'Prostate': 'Prostate adenocarcinoma', 'ER+ Breast': 'ER+ breast (HR+/HER2−)', 'Lung': 'Lung adenocarcinoma',
             'Melanoma': 'Cutaneous melanoma', 'Colorectal': 'Colorectal (MSS)'}
TYPE_SHORT = {'Prostate': 'Prostate', 'ER+ Breast': 'ER+ breast', 'Lung': 'Lung', 'Melanoma': 'Melanoma', 'Colorectal': 'Colorectal'}
LEV = ["shed_mult", "circ_clear_mult", "dorm_clear_mult", "dorm_maintenance", "organ_perm_scale", "pref_perm_scale", "valuation_threshold", "colonization_barrier"]
NEUT = dict(shed_mult=1.0, circ_clear_mult=1.0, dorm_clear_mult=1.0, dorm_maintenance=0.0, organ_perm_scale=1.0, pref_perm_scale=1.0,
            valuation_threshold=0.65, colonization_barrier=0.0)
PNAME = {"shed_mult": "Shedding-rate multiplier", "circ_clear_mult": "Circulating-cell clearance multiplier",
         "dorm_clear_mult": "Dormant-cell clearance multiplier", "dorm_maintenance": "Dormancy-maintenance strength",
         "organ_perm_scale": "Global organ-permissiveness scale", "pref_perm_scale": "Preferred-organ permissiveness scale",
         "valuation_threshold": "Establishment-checkpoint threshold", "colonization_barrier": "Colonization barrier"}
PSHORT = {"shed_mult": "Shedding", "circ_clear_mult": "Circulating clearance", "dorm_clear_mult": "Dormant clearance",
          "dorm_maintenance": "Dormancy maintenance", "organ_perm_scale": "Global permissiveness", "pref_perm_scale": "Preferred-organ permissiveness",
          "valuation_threshold": "Checkpoint threshold", "colonization_barrier": "Colonization barrier"}
LOWER_STRONGER = ('shed_mult', 'organ_perm_scale', 'pref_perm_scale')
OI = dict(black='#000000', orange='#E69F00', sky='#56B4E9', green='#009E73', yellow='#F0E442', blue='#0072B2', verm='#D55E00', pink='#CC79A7')
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 8.5, 'axes.titlesize': 9, 'axes.labelsize': 8.5, 'legend.fontsize': 7.5,
                     'axes.spines.top': False, 'axes.spines.right': False, 'figure.dpi': 100, 'savefig.dpi': 200,
                     'axes.grid': True, 'grid.alpha': 0.25, 'grid.linewidth': 0.5})

def wilson(x, n, z=1.959964):
    if n == 0: return (float('nan'), float('nan'))
    p = x / n; den = 1 + z * z / n; c = p + z * z / (2 * n); h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, (c - h) / den), min(1.0, (c + h) / den)

def wil_p(p, n):
    return wilson(int(round(p * n)), n)

def chi2_sf_df4(x): return math.exp(-x / 2) * (1 + x / 2)

def pct(x, d=1): return f'{100 * x:.{d}f}%'
def ci(lo, hi, d=1): return f'{100 * lo:.{d}f}–{100 * hi:.{d}f}%'

S = pd.read_csv(D + 'COMBINED_all_condition_summaries_with_targets.csv')
SH = pd.read_csv(H + 'COMBINED_all_condition_summaries_with_targets.csv')
NRUN = 2500
F = {}

# ------------------------------------------------------------------ inventory
F['n_conditions'] = len(S); F['n_unique_labels'] = int(S.condition.nunique()); F['n_runs'] = int(S.runs.sum())
F['runs_per_condition'] = int(S.runs.unique()[0]); assert S.runs.nunique() == 1
F['by_experiment'] = S.groupby('experiment').size().to_dict()
F['recon_checked'] = int(S.recon_runs_checked.sum()); F['recon_bad'] = int(S.recon_inconsistent.sum())
F['flags_all_true'] = bool(S.census_ok.all() and S.levy_ok.all() and S.consensus_ok.all())
F['verify'] = json.load(open(os.path.join(OUT, 'verify_raw_v4.json')))

# ------------------------------------------------------------------ baseline
b = S[S.condition == 'baseline'].iloc[0]
F['base'] = {k: float(b[k]) for k in ['shed_mean', 'cleared_frac', 'dorm_alive_mean', 'p_dorm_any', 'p_dorm_any_lo', 'p_dorm_any_hi', 'circ_alive_mean', 'overt_mean',
                                       'p_overt_any', 'p_overt_any_lo', 'p_overt_any_hi', 'overt_pref_share', 'p_eliminated', 'p_no_live_dissem', 'levy_mean']}
F['base']['p_elim_ci'] = wil_p(b.p_eliminated, NRUN)
bh = SH[SH.condition == 'baseline'].iloc[0]
F['base_hs'] = {k: float(bh[k]) for k in ['shed_mean', 'cleared_frac', 'dorm_alive_mean', 'p_dorm_any', 'circ_alive_mean', 'overt_mean', 'p_overt_any', 'overt_pref_share', 'p_eliminated', 'levy_mean']}
raw0 = pd.read_csv(D + 'raw_00_baseline.csv')
raw0['elim'] = (raw0.overt == 0) & (raw0.dorm_alive == 0)
rows = []
for t in TYPES:
    r = raw0[raw0.cancer == t]; n = len(r)
    po = int((r.overt > 0).sum()); pe = int(r.elim.sum()); lesions = int(r.overt.sum()); pref = int(r.overt_preferred.sum())
    rows.append(dict(type=t, n=n, shed=r.shed.mean(), p_overt=po / n, p_overt_ci=wilson(po, n), p_elim=pe / n, p_elim_ci=wilson(pe, n),
                     dorm=r.dorm_alive.mean(), dorm_se=r.dorm_alive.std(ddof=1) / math.sqrt(n), p_dorm=(r.dorm_alive > 0).mean(),
                     lesions=lesions, pref=pref, pref_share=pref / lesions if lesions else float('nan'),
                     pref_ci=wilson(pref, lesions) if lesions else (float('nan'),) * 2, circ_max=int(r.circ_alive.max()),
                     cleared_frac=r.cleared.sum() / r.shed.sum(), circ=r.circ_alive.mean()))
F['types'] = pd.DataFrame(rows)
F['base']['circ_max'] = int(raw0.circ_alive.max())
ty = F['types']
x_o = ty.p_overt * 500; F['chi2_overt'] = float(sum((o - 500 * ty.p_overt.mean()) ** 2 / (500 * ty.p_overt.mean()) + ((500 - o) - 500 * (1 - ty.p_overt.mean())) ** 2 / (500 * (1 - ty.p_overt.mean())) for o in x_o))
F['p_chi2_overt'] = chi2_sf_df4(F['chi2_overt'])
x_e = ty.p_elim * 500; pm = ty.p_elim.mean()
F['chi2_elim'] = float(sum((o - 500 * pm) ** 2 / (500 * pm) + ((500 - o) - 500 * (1 - pm)) ** 2 / (500 * (1 - pm)) for o in x_e)); F['p_chi2_elim'] = chi2_sf_df4(F['chi2_elim'])
th = SH[SH.condition == 'baseline'].iloc[0]
F['types_hs'] = {t: float(th[f'p_overt[{t}]']) for t in TYPES}
F['types_hs_dorm'] = {t: float(th[f'dorm_mean[{t}]']) for t in TYPES}

# ------------------------------------------------------------------ calibration
fq = pd.read_csv(D + 'calibration/fit_quality_all.csv')
F['fq'] = fq
pm = json.load(open(D + 'calibration/params_main_MSK.json')); pa = json.load(open(D + 'calibration/params_alt_RII.json')); ps = json.load(open(D + 'calibration/params_sens_shed2.json'))
phs = json.load(open(R + 'params.json'))
F['pm'], F['pa'], F['ps'], F['phs'] = pm, pa, ps, phs
F['cal_fit'] = pm['_calibration']['fit']; F['alt_fit'] = pa['_calibration']['fit']; F['s2_fit'] = ps['_calibration']['fit']
F['exit_ratio'] = {t: pm['cancers'][t]['overrides']['exit_p'] / ps['cancers'][t]['overrides']['exit_p'] for t in TYPES}

# ------------------------------------------------------------------ single-parameter analysis
sing = S[S.experiment.isin(['01_single_lever', '02_fine_tipping']) & (S.n_levers == 1)].drop_duplicates('condition')
F['n_single'] = int(len(sing)); F['n_single_grid'] = int(sing.groupby('levers_active').size().sum())
thr = {}
for l in LEV:
    d = sing[sing.levers_active == l].sort_values(l, ascending=l in LOWER_STRONGER)[::-1] if False else sing[sing.levers_active == l]
    d = d.sort_values(l, ascending=(l not in LOWER_STRONGER))   # weakest -> strongest
    row = {}
    for t in ('T_overt0', 'T_res0', 'T_both', 'T_both_strict'):
        ok = d[d[t]]; row[t] = float(ok.iloc[0][l]) if len(ok) else None
    best = d.loc[d.p_eliminated.idxmax()]; strongest = d.iloc[-1]
    row.update(max_p_elim=float(best.p_eliminated), max_at=float(best[l]), strongest=float(strongest[l]), s_p_overt=float(strongest.p_overt_any), s_p_dorm=float(strongest.p_dorm_any),
               s_p_elim=float(strongest.p_eliminated), s_overt_mean=float(strongest.overt_mean), s_dorm_mean=float(strongest.dorm_alive_mean), n_grid=int(len(d)))
    thr[l] = row
F['thr'] = thr
jt = json.load(open(D + 'results_single_lever_thresholds.json'))
for l in LEV:
    for t in ('T_overt0', 'T_res0', 'T_both', 'T_both_strict'):
        assert (jt[l][t] is None and thr[l][t] is None) or abs(jt[l][t] - thr[l][t]) < 1e-9, (l, t)
    assert abs(jt[l]['max_p_eliminated'] - thr[l]['max_p_elim']) < 1e-9
jh = json.load(open(H + 'results_single_lever_thresholds.json')); F['thr_hs'] = jh
sing_hs = SH[SH.experiment.isin(['01_single_lever', '02_fine_tipping']) & (SH.n_levers == 1)].drop_duplicates('condition')
F['sing'] = sing; F['sing_hs'] = sing_hs

pcs = pd.read_csv(D + 'results_per_cancer_single_lever.csv'); F['pcs'] = pcs
pt = {}
for l in ['valuation_threshold', 'organ_perm_scale', 'shed_mult', 'dorm_clear_mult']:
    for t in TYPES:
        d = pcs[(pcs.lever == l) & (pcs.cancer == t)].sort_values('value', ascending=(l not in LOWER_STRONGER))
        ok = d[d.p_elim >= 0.9]; pt[(l, t)] = float(ok.iloc[0].value) if len(ok) else None
        ok99 = d[d.p_elim >= 0.99]; pt[(l, t, 99)] = float(ok99.iloc[0].value) if len(ok99) else None
F['pt'] = pt

# ------------------------------------------------------------------ combinations
combo = S[(S.n_levers >= 2) & S.experiment.isin(['04_pairs', '05_triples', '06_quads_and_all'])].drop_duplicates('condition')
cs = {}
for n, g in combo.groupby('n_levers'):
    ng = g[~g.has_gate]
    cs[int(n)] = dict(n=len(g), both=int(g.T_both.sum()), both_ng=int((g.T_both & ~g.has_gate).sum()), n_ng=len(ng), n_g=len(g) - len(ng),
                      both_g=int((g.T_both & g.has_gate).sum()), best=float(g.p_eliminated.max()), best_ng=float(ng.p_eliminated.max()) if len(ng) else None,
                      med=float(g.p_eliminated.median()))
F['cs'] = cs
jc = json.load(open(D + 'results_combo_counts_by_size.json'))
for n in cs:
    assert jc[str(n)]['meeting_both'] == cs[n]['both'] and jc[str(n)]['meeting_both_nogate'] == cs[n]['both_ng']
jch = json.load(open(H + 'results_combo_counts_by_size.json')); F['cs_hs'] = jch
pairs = combo[combo.n_levers == 2]
F['pairs_ng_both'] = pairs[pairs.T_both & ~pairs.has_gate].sort_values('p_eliminated', ascending=False)[['condition', 'p_eliminated', 'p_overt_any', 'p_dorm_any']]
F['best_pair'] = pairs.sort_values('p_eliminated', ascending=False).iloc[0]
def cond(label): return S[S.condition == label].iloc[0]
F['all8'] = S[S.n_levers == 8].drop_duplicates('condition')[['condition', 'p_eliminated', 'p_overt_any', 'p_dorm_any']]
F['all7'] = S[S.n_levers == 7].drop_duplicates('condition')[['condition', 'p_eliminated', 'p_overt_any', 'p_dorm_any']]
syn = pd.read_csv(D + 'results_pair_synergy.csv'); F['syn'] = syn
syn_stats = {}
for m, g in syn.groupby('metric'):
    r = g.ratio_obs_over_exp
    syn_stats[m] = dict(n=len(g), med=float(r.median()), q1=float(r.quantile(.25)), q3=float(r.quantile(.75)), zero=int((g.observed == 0).sum()),
                        w10=int(((r >= .9) & (r <= 1.1)).sum()), w20=int(((r >= .8) & (r <= 1.2)).sum()), lt08=int((r < .8).sum()), gt12=int((r > 1.2).sum()),
                        lo=float(r.min()), hi=float(r.max()))
F['syn_stats'] = syn_stats
F['syn_extremes'] = {m: (g.sort_values('ratio_obs_over_exp').tail(4)[['pair', 'ratio_obs_over_exp']].values.tolist()) for m, g in syn.groupby('metric')}
synh = pd.read_csv(H + 'results_pair_synergy.csv'); F['syn_hs_med'] = synh.groupby('metric').ratio_obs_over_exp.median().to_dict()

# ------------------------------------------------------------------ timing
T = S[S.experiment == '03_timing'].copy()
T['set'] = T.condition.str.split('@').str[0]; T['start'] = T.start_month
base_pe = float(b.p_eliminated)
tim = {}
for s, g in T[T.condition != 'baseline'].groupby('set'):
    g = g.sort_values('start'); x = g.start.values; y = g.p_eliminated.values
    ben = y - base_pe; half = None
    if ben[0] > 0.05:
        target = ben[0] / 2
        for i in range(1, len(x)):
            if ben[i] <= target:
                half = float(x[i - 1] + (ben[i - 1] - target) / (ben[i - 1] - ben[i]) * (x[i] - x[i - 1])); break
    tim[s] = dict(x=x, pe=y, po=g.p_overt_any.values, ben1=float(ben[0]), half=half, mono=bool(np.all(np.diff(y) <= 1e-12)),
                  pe_ci=[wil_p(v, NRUN) for v in y])
F['tim'] = tim
Th = SH[SH.experiment == '03_timing'].copy(); Th['set'] = Th.condition.str.split('@').str[0]
F['tim_hs_bundle'] = Th[Th.set == 'bundle_moderate'].sort_values('start_month')[['start_month', 'p_eliminated', 'p_overt_any']]
F['tim_bundle'] = T[T.set == 'bundle_moderate'].sort_values('start')[['start', 'p_eliminated', 'p_overt_any', 'p_dorm_any']]


# hand-set timing half-benefit (baseline P(resid-free)=0 so equals half of month-1 value)
def half_benefit(g, base_val):
    g = g.sort_values('start'); x = g.start.values; y = g.p_eliminated.values; ben = y - base_val
    if ben[0] <= 0.05: return None
    tgt = ben[0] / 2
    for i in range(1, len(x)):
        if ben[i] <= tgt: return float(x[i - 1] + (ben[i - 1] - tgt) / (ben[i - 1] - ben[i]) * (x[i] - x[i - 1]))
    return None
Th2 = SH[SH.experiment == '03_timing'].copy(); Th2['set'] = Th2.condition.str.split('@').str[0]; Th2['start'] = Th2.start_month
F['tim_hs_half'] = {s_: half_benefit(g, float(bh.p_eliminated)) for s_, g in Th2[Th2.condition != 'baseline'].groupby('set')}
F['tim_hs'] = {s_: g.sort_values('start').p_eliminated.values for s_, g in Th2[Th2.condition != 'baseline'].groupby('set')}
for s_ in F['tim']:
    t_ = F['tim'][s_]; t_['retained108'] = float((t_['pe'][-1] - base_pe) / (t_['pe'][0] - base_pe)) if t_['ben1'] > 0.05 else None
F['prost5'] = dict(model=F['cal_fit']['Prostate']['p_ov60'], ci=wilson(int(round(F['cal_fit']['Prostate']['p_ov60'] * 20000)), 20000), obs=0.018)

# ------------------------------------------------------------------ consistency audits
iso = pd.read_csv(D + 'isolation_test_summary.csv'); F['iso'] = iso
iso_h = pd.read_csv(H + 'isolation_test_summary.csv'); F['iso_hs'] = iso_h
aud = json.load(open(D + 'audit_summary.json')); F['audit'] = aud
F['audit_events'] = {t: sum(1 for _ in open(D + f'audit_eventlog_{t.replace("+", "plus").replace(" ", "_")}.csv')) - 1 for t in TYPES}

# ------------------------------------------------------------------ reference table
rt = pd.read_csv(R + 'data_reference_table.csv'); F['rt_n'] = len(rt)
F['rt_verified'] = int(rt.verification_status.str.startswith('verified').sum())
F['rt_unverified'] = int(rt.verification_status.str.startswith('unverified').sum())
prov = pd.read_csv(R + 'params_provenance.csv'); F['prov'] = prov
F['hash'] = '5cef3c42b1163afe4d3f0dd5b912122554dd97173a6b3f2f3eb2e670d5334bcb'

# ================================================================== FIGURES
def save(fig, name):
    fig.savefig(os.path.join(FIG, name), bbox_inches='tight'); plt.close(fig)

def fig_calibration():
    fig, ax = plt.subplots(1, 3, figsize=(10.5, 3.5), gridspec_kw=dict(width_ratios=[1.35, 1, 1]))
    # A: incidence
    inc = fq[(fq.scenario == 'main_MSK') & fq.target.str.contains('overt lesion by')]
    a = ax[0]; xs = np.arange(len(inc))
    for i, (_, r) in enumerate(inc.iterrows()):
        lo, hi = [float(v) for v in r.target_range.split('-')]
        a.plot([i - 0.14] * 2, [lo, hi], color=OI['black'], lw=3, alpha=0.25, solid_capstyle='butt')
        a.plot(i - 0.14, r.target_value, 'D', color=OI['black'], ms=5, label='Source-derived target (range)' if i == 0 else None)
        mlo, mhi = [float(v) for v in r.model_ci95.split('-')]
        a.errorbar(i + 0.14, r.model_value, yerr=[[r.model_value - mlo], [mhi - r.model_value]], fmt='o', color=OI['blue'], ms=5, capsize=3, label='Model (95% CI)' if i == 0 else None)
    a.set_xticks(xs); a.set_xticklabels([f"{TYPE_SHORT[r.tumor_type]}\n{'10 y' if 'month 120' in r.target else '5 y'}" for _, r in inc.iterrows()])
    a.set_ylabel('Probability of ≥1 overt lesion'); a.set_title('A  Cumulative incidence'); a.legend(frameon=False, loc='upper left'); a.set_ylim(0, 0.31)
    # B: pooled targets, three scenarios
    sc = [('main_MSK', 'Main fit', OI['blue']), ('alt_RII', 'Alt. organ weights', OI['green']), ('sens_shed2', 'Shedding fixed (×94)', OI['verm'])]
    bb = ax[1]
    names = [('fraction of shed cells cleared in circulation', 'Lost in\ncirculation'), ('fraction of shed cells that ever become dormant', 'Ever\ndormant')]
    for j, (key, lab) in enumerate(names):
        tv = fq[(fq.scenario == 'main_MSK') & (fq.target == key)].target_value.iloc[0]
        bb.plot(j, tv, 'D', color=OI['black'], ms=5, label='Target' if j == 0 else None)
        for k, (s, sl, col) in enumerate(sc):
            mv = fq[(fq.scenario == s) & (fq.target == key)].model_value.iloc[0]
            bb.plot(j + (k - 1) * 0.16 + 0.0, mv, 'o', color=col, ms=5, label=sl if j == 0 else None)
    bb.set_xticks([0, 1]); bb.set_xticklabels([n[1] for n in names]); bb.set_ylim(0, 0.5); bb.set_ylabel('Fraction of shed cells'); bb.set_title('B  Cell-fate fractions'); bb.legend(frameon=False, loc='upper left', fontsize=6.8); bb.set_xlim(-0.5, 1.5)
    # C: Braun
    c = ax[2]; key = 'P(>=1 dormant cell alive at month 120)'
    tv = fq[(fq.scenario == 'main_MSK') & (fq.target == key)].target_value.iloc[0]
    c.plot(0, tv, 'D', color=OI['black'], ms=5)
    for k, (s, sl, col) in enumerate(sc):
        r = fq[(fq.scenario == s) & (fq.target == key)].iloc[0]; lo, hi = [float(v) for v in r.model_ci95.split('-')]
        c.errorbar(0.2 * (k - 1) + 0.0, r.model_value, yerr=[[r.model_value - lo], [hi - r.model_value]], fmt='o', color=col, ms=5, capsize=3)
    c.set_xlim(-0.5, 0.5); c.set_ylim(0, 1.05); c.set_xticks([0]); c.set_xticklabels(['ER+ breast,\nmonth 120']); c.set_ylabel('P(≥1 disseminated cell alive)'); c.set_title('C  Bone-marrow DTC prevalence')
    fig.tight_layout(); save(fig, 'fig1_calibration_fit.png')

def fig_organs():
    fig, axs = plt.subplots(2, 5, figsize=(11, 5.0), sharey=True)
    for row, (scn, ttl) in enumerate([('main_MSK', 'MSK-MET weights'), ('alt_RII', 'Riihimäki weights')]):
        for j, t in enumerate(TYPES):
            a = axs[row, j]; d = fq[(fq.scenario == scn) & (fq.tumor_type == t) & fq.target.str.startswith('share of overt lesions in')]
            organs = [x.split(' in ')[1].split(' (')[0] for x in d.target]; n = int(d.target.iloc[0].split('n lesions=')[1].rstrip(')'))
            tv = d.target_value.values; mv = d.model_value.values
            lo = np.array([float(s.split('-')[0]) for s in d.model_ci95]); hi = np.array([float(s.split('-')[1]) for s in d.model_ci95])
            x = np.arange(len(d)); a.bar(x - 0.2, tv, 0.38, color='#bbbbbb', label='Source share')
            a.bar(x + 0.2, mv, 0.38, color=OI['blue'] if row == 0 else OI['green'], yerr=[mv - lo, hi - mv], capsize=2, error_kw=dict(lw=0.8), label='Model share (95% CI)')
            a.set_xticks(x); a.set_xticklabels(organs, rotation=35, ha='right'); a.set_ylim(0, 0.75)
            tvd = fq[(fq.scenario == scn) & (fq.tumor_type == t) & fq.target.str.contains('variation')].model_value.iloc[0]
            a.set_title(f'{TYPE_SHORT[t]}\nTVD {tvd:.3f}', fontsize=8.5)
            if j == 0: a.set_ylabel(f'{ttl}\nShare of overt lesions')
    axs[0, 0].legend(frameon=False, fontsize=6.8, loc='upper right')
    fig.tight_layout(); save(fig, 'fig2_organ_distribution.png')

def fig_baseline():
    fig, ax = plt.subplots(1, 4, figsize=(11, 2.9)); x = np.arange(5); lab = [TYPE_SHORT[t] for t in TYPES]
    def bars(a, vals, cis, title, yl, color):
        err = [[v - c[0] for v, c in zip(vals, cis)], [c[1] - v for v, c in zip(vals, cis)]]
        a.bar(x, vals, 0.65, color=color, yerr=err, capsize=2.5, error_kw=dict(lw=0.9)); a.set_xticks(x); a.set_xticklabels(lab, rotation=35, ha='right'); a.set_title(title); a.set_ylabel(yl)
    bars(ax[0], ty.p_overt.values, ty.p_overt_ci.tolist(), 'A  Any overt lesion', 'Probability', OI['verm'])
    bars(ax[1], ty.p_elim.values, ty.p_elim_ci.tolist(), 'B  No overt, no dormant', 'Probability', OI['green'])
    ax[2].bar(x, ty.dorm.values, 0.65, color=OI['sky'], yerr=1.959964 * ty.dorm_se.values, capsize=2.5, error_kw=dict(lw=0.9)); ax[2].set_xticks(x); ax[2].set_xticklabels(lab, rotation=35, ha='right'); ax[2].set_title('C  Dormant cells at month 120'); ax[2].set_ylabel('Mean per run')
    bars(ax[3], ty.pref_share.values, ty.pref_ci.tolist(), 'D  Lesions in preferred organ', 'Share of lesions', OI['orange'])
    fig.tight_layout(); save(fig, 'fig3_baseline_by_type.png')

def logistic_axis(a, l):
    if l == 'shed_mult': a.set_xscale('symlog', linthresh=0.01, linscale=0.4); a.set_xlim(1.05, -0.003)
    elif l == 'dorm_clear_mult': a.set_xscale('log')
    elif l in LOWER_STRONGER: a.set_xlim(1.0, 0.0 if l != 'organ_perm_scale' else 0.05) if l != 'pref_perm_scale' else a.set_xlim(1.0, 0.1)

def fig_dose():
    fig, axs = plt.subplots(2, 4, figsize=(11, 5.4), sharey=True)
    for a, l in zip(axs.flat, LEV):
        d = sing[sing.levers_active == l].sort_values(l)
        base0 = pd.DataFrame([dict(**{l: NEUT[l]}, p_eliminated=b.p_eliminated, p_overt_any=b.p_overt_any, p_dorm_any=b.p_dorm_any)])
        d = pd.concat([d[[l, 'p_eliminated', 'p_overt_any', 'p_dorm_any']], base0]).sort_values(l)
        for col, key, lab, c in [('p_eliminated', 'e', 'No overt, no dormant', OI['green']), ('p_overt_any', 'o', 'Any overt lesion', OI['verm']), ('p_dorm_any', 'd', 'Any dormant cell', OI['blue'])]:
            lo = [wil_p(v, NRUN)[0] for v in d[col]]; hi = [wil_p(v, NRUN)[1] for v in d[col]]
            a.fill_between(d[l], lo, hi, color=c, alpha=0.2, lw=0); a.plot(d[l], d[col], '-o', color=c, ms=2.5, lw=1.2, label=lab)
        a.axvline(NEUT[l], color='k', ls=':', lw=0.8)
        logistic_axis(a, l)
        a.set_title(PSHORT[l], fontsize=9); a.set_xlabel({'shed_mult':'Multiplier','circ_clear_mult':'Multiplier','dorm_clear_mult':'Multiplier','dorm_maintenance':'Strength (0–1)','organ_perm_scale':'Scale (axis reversed)','pref_perm_scale':'Scale (axis reversed)','valuation_threshold':'Threshold (baseline 0.65)','colonization_barrier':'Added threshold'}[l] + (' (axis reversed)' if l=='shed_mult' else ''), fontsize=7.5); a.set_ylim(-0.02, 1.02)
    for a in axs[:, 0]: a.set_ylabel('Probability (per run)')
    axs[0, 0].legend(frameon=False, loc='center left', fontsize=6.8)
    fig.tight_layout(); save(fig, 'fig4_single_parameter_dose_response.png')

def fig_types():
    fig, axs = plt.subplots(1, 4, figsize=(11, 2.9), sharey=True); cols = [OI['blue'], OI['orange'], OI['verm'], OI['green'], OI['pink']]
    for a, l in zip(axs, ['shed_mult', 'organ_perm_scale', 'dorm_clear_mult', 'valuation_threshold']):
        for t, c in zip(TYPES, cols):
            d = pcs[(pcs.lever == l) & (pcs.cancer == t)].sort_values('value')
            a.plot(d.value, d.p_elim, '-o', ms=2.2, lw=1.1, color=c, label=TYPE_SHORT[t])
        logistic_axis(a, l); a.set_title(PSHORT[l]); a.set_xlabel(PNAME[l] + (' (reversed)' if l in LOWER_STRONGER else ''), fontsize=7.2); a.set_ylim(-0.02, 1.02)
    axs[0].set_ylabel('P(no overt, no dormant)\n500 runs per point'); axs[0].legend(frameon=False, fontsize=6.8, loc='lower left')
    fig.tight_layout(); save(fig, 'fig8_by_tumor_type.png')

def fig_combos():
    fig, ax = plt.subplots(1, 3, figsize=(11, 3.5), gridspec_kw=dict(width_ratios=[1.2, 1, 1.15]))
    rng = np.random.default_rng(3); a = ax[0]
    for n, g in combo.groupby('n_levers'):
        for gate, col, off in [(False, OI['blue'], -0.15), (True, OI['verm'], 0.15)]:
            v = g[g.has_gate == gate].p_eliminated.values
            if len(v): a.scatter(n + off + rng.uniform(-0.1, 0.1, len(v)), v, s=6, color=col, alpha=0.6, lw=0, label=('Checkpoint threshold changed' if gate else 'Checkpoint threshold unchanged') if n == 2 else None)
    a.axhline(b.p_eliminated, color='k', ls=':', lw=0.8); a.set_xlabel('Number of parameters changed'); a.set_ylabel('P(no overt, no dormant)'); a.set_title('A  All multi-parameter conditions'); a.set_ylim(0.55, 1.02); a.legend(frameon=False, fontsize=6.8, loc='lower right')
    a = ax[1]; ns = sorted(cs); w = 0.38; xs = np.arange(len(ns))
    a.bar(xs - w / 2, [cs[n]['both_ng'] / max(cs[n]['n_ng'], 1) if cs[n]['n_ng'] else np.nan for n in ns], w, color=OI['blue'], label='Checkpoint unchanged')
    a.bar(xs + w / 2, [cs[n]['both_g'] / max(cs[n]['n_g'], 1) if cs[n]['n_g'] else np.nan for n in ns], w, color=OI['verm'], label='Checkpoint changed')
    a.set_xticks(xs); a.set_xticklabels(ns); a.set_xlabel('Number of parameters changed'); a.set_ylabel('Fraction meeting both criteria'); a.set_title('B  Criterion attainment'); a.legend(frameon=False, fontsize=6.8); a.set_ylim(0, 1.05)
    a = ax[2]; P = combo[combo.n_levers == 2]; mat = pd.DataFrame(np.nan, index=LEV, columns=LEV)
    for _, r in P.iterrows():
        x, y = r.levers_active.split('+'); v = max(np.nan_to_num(mat.loc[x, y], nan=-1), r.p_eliminated); mat.loc[x, y] = v; mat.loc[y, x] = v
    im = a.imshow(mat.values.astype(float), vmin=0, vmax=1, cmap='viridis'); a.set_xticks(range(8)); a.set_yticks(range(8))
    short = ['Shed', 'Circ.clr', 'Dorm.clr', 'Dorm.maint', 'Glob.perm', 'Pref.perm', 'Checkpoint', 'Barrier']
    a.set_xticklabels(short, rotation=60, ha='right', fontsize=7); a.set_yticklabels(short, fontsize=7); a.grid(False); a.set_title('C  Best pair outcome')
    cb = fig.colorbar(im, ax=a, fraction=0.046); cb.set_label('Max P(no overt, no dormant)')
    fig.tight_layout(); save(fig, 'fig5_combinations.png')

def fig_interaction():
    fig, ax = plt.subplots(1, 2, figsize=(9, 3.3), sharey=True)
    for a, (m, ttl) in zip(ax, [('overt_mean', 'A  Overt lesions per run'), ('dorm_alive_mean', 'B  Dormant cells per run')]):
        g = syn[syn.metric == m].sort_values('ratio_obs_over_exp').reset_index(drop=True); r = g.ratio_obs_over_exp.values
        pos = r > 0; a.axhspan(0.9, 1.1, color='grey', alpha=0.2, lw=0)
        a.scatter(np.where(pos)[0], r[pos], s=8, color=OI['blue']); a.scatter(np.where(~pos)[0], np.full((~pos).sum(), 0.04), s=14, marker='v', color=OI['verm'])
        a.axhline(1, color='k', lw=0.8); a.set_yscale('log'); a.set_ylim(0.03, 3); a.set_title(ttl); a.set_xlabel('Parameter pair (ranked)')
    ax[0].set_ylabel('Observed / independent-action expectation'); ax[0].text(2, 0.055, 'observed = 0', color=OI['verm'], fontsize=7)
    fig.tight_layout(); save(fig, 'fig6_interactions.png')

def fig_timing():
    fig, ax = plt.subplots(1, 2, figsize=(10, 3.7)); names = {'bundle_moderate': 'Six-parameter moderate bundle', 'valuation_threshold=0.80': 'Checkpoint threshold 0.80', 'shed_mult=0.25': 'Shedding ×0.25',
                                                                 'organ_perm_scale=0.4': 'Global permissiveness ×0.4', 'dorm_clear_mult=20': 'Dormant clearance ×20', 'dorm_maintenance=0.8': 'Dormancy maintenance 0.8', 'circ_clear_mult=1.5': 'Circulating clearance ×1.5'}
    cols = [OI['black'], OI['verm'], OI['blue'], OI['green'], OI['orange'], OI['pink'], OI['sky']]
    for (k, nm), c in zip(names.items(), cols):
        t = tim[k]; ax[0].plot(t['x'], t['pe'], '-o', ms=3, lw=1.2, color=c, label=nm); ax[1].plot(t['x'], t['po'], '-o', ms=3, lw=1.2, color=c)
        if k == 'bundle_moderate':
            ax[0].fill_between(t['x'], [v[0] for v in t['pe_ci']], [v[1] for v in t['pe_ci']], color=c, alpha=0.15, lw=0)
    ax[0].axhline(b.p_eliminated, color='k', ls=':', lw=0.8); ax[1].axhline(b.p_overt_any, color='k', ls=':', lw=0.8)
    ax[0].set_ylabel('P(no overt, no dormant)'); ax[1].set_ylabel('P(any overt lesion)')
    for a, tt in zip(ax, ['A', 'B']): a.set_xlabel('Month at which perturbation begins'); a.set_xticks([1, 12, 24, 36, 60, 84, 108])
    ax[0].set_title('A  Full elimination'); ax[1].set_title('B  Overt colonization')
    h, l = ax[0].get_legend_handles_labels(); fig.legend(h, l, loc='lower center', ncol=4, frameon=False, fontsize=7); fig.tight_layout(rect=(0, 0.1, 1, 1)); save(fig, 'fig7_onset_timing.png')

def fig_compare():
    fig, ax = plt.subplots(1, 4, figsize=(11.5, 3.2))
    a = ax[0]; keys = [('p_dorm_any', 'P(≥1 dormant\nat month 120)'), ('p_overt_any', 'P(any overt)'), ('p_eliminated', 'P(no overt,\nno dormant)')]; x = np.arange(3)
    a.bar(x - 0.2, [F['base_hs'][k] for k, _ in keys], 0.38, color='#999999', label='Hand-set run'); a.bar(x + 0.2, [F['base'][k] for k, _ in keys], 0.38, color=OI['blue'], label='Data-calibrated run')
    a.set_xticks(x); a.set_xticklabels([l for _, l in keys], fontsize=7); a.set_title('A  Baseline'); a.legend(frameon=False, fontsize=6.8); a.set_ylabel('Probability')
    a = ax[1]; x = np.arange(5)
    for i, t in enumerate(TYPES):
        a.plot([i, i], [F['types_hs'][t], ty.p_overt[i]], color='#888888', lw=1)
    a.plot(x, [F['types_hs'][t] for t in TYPES], 's', color='#777777', label='Hand-set'); a.plot(x, ty.p_overt.values, 'o', color=OI['blue'], label='Data-calibrated')
    a.set_xticks(x); a.set_xticklabels([TYPE_SHORT[t] for t in TYPES], rotation=35, ha='right'); a.set_title('B  P(any overt) by type'); a.legend(frameon=False, fontsize=6.8)
    a = ax[2]
    for df, c, lab in [(sing_hs, '#777777', 'Hand-set'), (sing, OI['blue'], 'Data-calibrated')]:
        d = df[df.levers_active == 'valuation_threshold'].sort_values('valuation_threshold'); d = pd.concat([pd.DataFrame([dict(valuation_threshold=0.65, p_eliminated=(F['base_hs'] if c == '#777777' else F['base'])['p_eliminated'])]), d[['valuation_threshold', 'p_eliminated']]])
        a.plot(d.valuation_threshold, d.p_eliminated, '-o', ms=3, color=c, label=lab)
    a.set_xlabel('Checkpoint threshold'); a.set_title('C  Checkpoint-threshold sweep'); a.set_ylabel('P(no overt, no dormant)'); a.set_xlim(0.64, 1.0); a.legend(frameon=False, fontsize=6.8, loc='lower right')
    a = ax[3]; hb = F['tim_hs_bundle']; cb = F['tim_bundle']
    a.plot(hb.start_month, hb.p_eliminated, '-o', ms=3, color='#777777', label='Hand-set'); a.plot(cb.start, cb.p_eliminated, '-o', ms=3, color=OI['blue'], label='Data-calibrated')
    a.set_xlabel('Month at which bundle begins'); a.set_title('D  Onset series, moderate bundle'); a.set_ylabel('P(no overt, no dormant)'); a.legend(frameon=False, fontsize=6.8, loc='lower left')
    fig.tight_layout(); save(fig, 'fig9_hand_set_vs_calibrated.png')

def make_all():
    for f in [fig_calibration, fig_organs, fig_baseline, fig_dose, fig_types, fig_combos, fig_interaction, fig_timing, fig_compare]: f()

if __name__ == '__main__':
    make_all(); print('figures written to', FIG)
    print(json.dumps({k: (v if isinstance(v, (int, float, str, bool, dict, list)) else str(type(v))) for k, v in F.items() if k in ('base', 'cs', 'thr', 'syn_stats', 'exit_ratio', 'chi2_overt', 'p_chi2_overt', 'chi2_elim', 'p_chi2_elim')}, indent=1, default=str)[:6000])
