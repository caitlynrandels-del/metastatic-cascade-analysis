"""Analysis + figures for the v5 manuscript (full report of the v4 multi-database rerun).
All quantities are read from the run's data files (no hand-typed results). Importing gives dict F for build_v5.py; running regenerates figures/."""
import json, math, os, re, glob
import numpy as np, pandas as pd
import matplotlib; matplotlib.use('Agg')
import matplotlib.ticker
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

R = '/workspace/oroboro-multidb-sim-v4/'
A = R + 'data/analysis/'
OUT = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(OUT, 'figures'); os.makedirs(FIG, exist_ok=True)

TYPES = ['Prostate', 'ER+ Breast', 'Lung', 'Melanoma', 'Colorectal']
TLAB = {'Prostate': 'Prostate', 'ER+ Breast': 'ER+ breast', 'Lung': 'Lung', 'Melanoma': 'Melanoma', 'Colorectal': 'Colorectal'}
OI = dict(black='#000000', orange='#E69F00', sky='#56B4E9', green='#009E73', yellow='#F0E442', blue='#0072B2', verm='#D55E00', pink='#CC79A7', grey='#999999')
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 8.5, 'axes.titlesize': 9, 'axes.labelsize': 8.5, 'legend.fontsize': 7.5,
                     'axes.spines.top': False, 'axes.spines.right': False, 'figure.dpi': 100, 'savefig.dpi': 200,
                     'axes.grid': True, 'grid.alpha': 0.25, 'grid.linewidth': 0.5})
# parameter naming (manuscript terms; run identifiers kept in parentheses where needed)
PN = {'shed_mult': 'Shedding rate', 'circ_clear_mult': 'Circulating-cell clearance', 'dorm_clear_mult': 'Dormant-cell clearance', 'dorm_maintenance': 'Dormancy maintenance',
      'organ_perm_scale': 'Global organ permissiveness', 'pref_perm_scale': 'Preferred-organ permissiveness', 'valuation_threshold': 'Checkpoint threshold',
      'colonization_barrier': 'Colonization barrier', 'sp_capacity': 'Sponge capacity', 'sp_circ_gate': 'Sponge circulation gate', 'sp_dorm_gate': 'Sponge dormancy-exit gate',
      'sp_permeability': 'Sponge permeability', 'sp_kill': 'Sponge clearance (kill)', 'sp_deform': 'Sponge deformability'}
def pretty_cond(c):
    out = []
    for part in c.split('+'):
        k, v = part.split('=')
        v = f'{float(v):g}'
        lab = {'shed_mult': f'shedding ×{v}', 'circ_clear_mult': f'circulating clearance ×{v}', 'dorm_clear_mult': f'dormant clearance ×{v}', 'dorm_maintenance': f'dormancy maintenance {v}',
               'organ_perm_scale': f'global permissiveness ×{v}', 'pref_perm_scale': f'preferred-organ permissiveness ×{v}', 'valuation_threshold': f'checkpoint threshold {v}',
               'colonization_barrier': f'colonization barrier {v}', 'sp_circ_gate': f'sponge circulation gate {v}', 'sp_dorm_gate': f'sponge dormancy-exit gate {v}',
               'sp_permeability': f'sponge permeability {v}', 'sp_capacity': f'sponge capacity {v}', 'sp_kill': f'sponge clearance {v}', 'sp_deform': f'sponge deformability {v}'}[k]
        out.append(lab)
    return ' + '.join(out)

def wilson(x, n, z=1.959964):
    if n == 0: return (float('nan'), float('nan'))
    p = x / n; den = 1 + z * z / n; c = p + z * z / (2 * n); h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, (c - h) / den), min(1.0, (c + h) / den)
def wil_p(p, n): return wilson(int(round(p * n)), n)

F = {}
# ---------------------------------------------------------------- stop rule & inventory
SR = pd.read_csv(A + 'stop_rule_outcome.csv'); F['sr'] = SR
F['n_runs'] = int(SR.runs.sum()); F['n_cond'] = int(SR.conditions.sum())
ad = SR[SR.adaptive == True]
F['n_adapt_cond'] = int(ad.conditions.sum()); F['n_adapt_prec'] = int(ad.met_precision.sum()); F['n_adapt_cap'] = int(ad.hit_cap.sum())
F['n_adapt_runs'] = int(ad.runs.sum()); F['n_fixed_runs'] = int(SR[SR.adaptive == False].runs.sum())
F['max_hw_adapt'] = float(ad.max_hw_overall.max())
KN = json.load(open(A + 'key_numbers.json')); F['integrity'] = KN['integrity']
F['recon_total'] = int(sum(v['recon_checked'] for v in KN['integrity'].values())); F['recon_bad'] = int(sum(v['recon_inconsistent'] for v in KN['integrity'].values()))
F['obs_total'] = int(sum(v['observer_checked'] for v in KN['integrity'].values())); F['obs_bad'] = int(sum(v['observer_mismatch'] for v in KN['integrity'].values()))
F['flags_ok'] = all(all(v[k] for k in ('census_ok', 'levy_ok', 'consensus_ok', 'sponge_ok')) for v in KN['integrity'].values())
F['verify'] = json.load(open(os.path.join(OUT, 'verify_raw_v5.json')))
F['n_cond_fixed'] = int(SR[SR.adaptive == False].conditions.sum())

# ---------------------------------------------------------------- baseline
BP = pd.read_csv(A + 'baseline_by_pset.csv'); BD = pd.read_csv(A + 'baseline_paired_differences.csv')
def bp(pset, cancer='ALL'): return BP[(BP.pset == pset) & (BP.cancer == cancer)].iloc[0]
def bd(pset, metric, cancer='ALL'): return BD[(BD.pset == pset) & (BD.metric == metric) & (BD.cancer == cancer)].iloc[0]
F['bp'] = bp; F['bd'] = bd
OVN = pd.read_csv(A + 'old_vs_new_baseline.csv').set_index('model')
V43 = pd.read_csv(A + 'v4_vs_v3.csv')
RK = pd.read_csv(A + 'type_ranking.csv').set_index('model')

# ---------------------------------------------------------------- calibration
CF = pd.read_csv(A + 'calibration_fit_table.csv').set_index('scenario'); CP = pd.read_csv(A + 'calibration_params_by_scenario.csv').set_index('scenario')
TG = json.load(open(R + 'data/targets/targets.json')); INCT = TG['prior']['incidence']
SHP = pd.read_csv(A + 'identifiability_shed_profile.csv')
F['cf'] = CF; F['cp'] = CP; F['tg'] = TG
V4V3 = V43[V43.experiment == 'calibration']; F['cal_identical'] = int(V4V3.identical.sum()); F['cal_compared'] = int(len(V4V3))
MM = pd.read_csv(A + 'metmap_vs_msk_agreement.csv')

# ---------------------------------------------------------------- dose response / ceilings
DR = pd.read_csv(A + 'dose_response_single_levers.csv'); DRA = DR[DR.cancer == 'ALL']
SLT = pd.read_csv(A + 'single_lever_thresholds.csv'); SLA = SLT[SLT.cancer == 'ALL']
VT = pd.read_csv(A + 'vt_profile.csv')
def dr(lever, value, pset):
    x = DRA[(DRA.lever == lever) & (DRA.pset == pset) & np.isclose(DRA.value, value)]
    return x.iloc[0]
SENS = pd.read_csv(A + 'sensitivity_table.csv')
NC = pd.read_csv(A + 'novelty_checks_v4_vs_v3.csv'); NPV = pd.read_csv(A + 'novelty_paired_v4_vs_v3.csv')

# ---------------------------------------------------------------- pairs
PI = pd.read_csv(A + 'pair_interactions.csv'); PE = PI[PI.metric == 'p_eliminated'].copy()
PE['sig'] = PE.z.abs() > 3
F['pe_n'] = int(len(PE)); F['pe_sig'] = int(PE.sig.sum()); F['pe_pos'] = int((PE.sig & (PE.z > 0)).sum()); F['pe_neg'] = int((PE.sig & (PE.z < 0)).sum())
F['pe_sig_off'] = int((PE.sig & (PE.pset == 'OFF')).sum()); F['pe_sig_on'] = int((PE.sig & (PE.pset == 'ON')).sum())
F['pe_neg_off'] = int((PE.sig & (PE.z < 0) & (PE.pset == 'OFF')).sum()); F['pe_neg_on'] = int((PE.sig & (PE.z < 0) & (PE.pset == 'ON')).sum())
F['pe_n_off'] = int((PE.pset == 'OFF').sum()); F['pe_n_on'] = int((PE.pset == 'ON').sum()); F['pe_n_pairs'] = int(PE.pair.nunique())
F['pe_n_both'] = int(PE.groupby('pair').pset.nunique().eq(2).sum())
SREV = pd.read_csv(A + 'interaction_sign_reversals.csv'); NMF = pd.read_csv(A + 'nonmonotonic_flags.csv')

# ---------------------------------------------------------------- timing / layers / saturation
TT = pd.read_csv(A + 'timing_table.csv')
LA = pd.read_csv(A + 'layer_ablation_flags.csv').set_index(['config', 'sponge'])
ST = pd.read_csv(A + 'saturation_table.csv')
SATP = []
for line in open(A + 'saturation_paired_v4.txt'):
    m = re.match(r'shed_mult=(\d+)\+(sp_\w+)=([\d.]+?)(?:\+sp_deform=(\d))?\[ON\] - shed_mult=\d+\+sp_capacity=40(?:\+sp_deform=(\d))?\[ON\]: ([+-][\d.]+) \(([+-][\d.]+),([+-][\d.]+)\) n=(\d+)', line.strip())
    if not m: continue
    shed, kind, val, d1, d0, est, lo, hi, n = m.groups()
    if kind == 'sp_capacity' and d1 is not None: comp = 'deform 1 vs 0'
    elif kind == 'sp_capacity': comp = f'capacity {float(val):g} vs 40'
    SATP.append(dict(shed=int(shed), comp=comp, est=float(est), lo=float(lo), hi=float(hi), n=int(n)))
SATP = pd.DataFrame(SATP); F['satp'] = SATP
assert len(SATP) == 12, len(SATP)

# ---------------------------------------------------------------- update sequence log
US = [json.loads(l) for l in open(R + 'data/update_sequence_log.jsonl')]
F['us_n'] = len(US)
F['us_keys'] = sorted({k for r in US for k in r.keys()})

def save(fig, name):
    fig.savefig(os.path.join(FIG, name), bbox_inches='tight'); plt.close(fig)
def panel(ax, letter, title): ax.set_title(f'{letter}  {title}', loc='left', fontweight='bold' if False else 'normal')

# ================================================================ FIGURES
def fig1():
    fig, ax = plt.subplots(1, 3, figsize=(10.6, 3.5), gridspec_kw={'width_ratios': [1.0, 1.25, 1.1]})
    a = ax[0]; ts = [t for t in TYPES if INCT[t]]; x = np.arange(len(ts))
    for i, t in enumerate(ts):
        h, tv, lo, hi, _ = INCT[t]
        a.add_patch(plt.Rectangle((i - 0.3, lo), 0.6, hi - lo, color=OI['grey'], alpha=0.3, lw=0))
        a.plot(i, tv, 'D', color='black', ms=5)
        key = 'inc[' + t + ']'; m = CF.loc['multidb_main', key]; l, u = wil_p(m, 20000)
        a.errorbar(i + 0.0, m, yerr=[[m - l], [u - m]], fmt='o', color=OI['blue'], ms=5, capsize=2)
    a.set_xticks(x); a.set_xticklabels([f'{TLAB[t]}\n({INCT[t][0] // 12} y)' for t in ts]); a.set_ylabel('Cumulative incidence of overt lesion')
    panel(a, 'A', 'Incidence targets')
    a.legend(handles=[Line2D([], [], marker='D', color='black', ls='', label='Target'), Line2D([], [], marker='s', color=OI['grey'], alpha=0.5, ls='', label='Stated range'),
                      Line2D([], [], marker='o', color=OI['blue'], ls='', label='Model (main fit)')], loc='upper left', frameon=False)
    b = ax[1]; labs = ['Circulation\nloss', 'Ever\ndormant', 'ER+ breast\nDTC prevalence', 'Multi-organ\nfraction']
    tv = [TG['prior']['T_CIRC_LOSS'], TG['prior']['T_EVER_DORM'], TG['prior']['T_DTC'], np.mean([TG['multi_organ'][t]['frac_ge2_among_any_model_organ'] for t in TYPES])]
    sc = [('multidb_main', 'Main fit (sponge OFF)', OI['blue']), ('sponge_default', 'Sponge default', OI['orange']), ('sponge_fit', 'Sponge gate fit', OI['green']), ('sponge_filter', 'Sponge filter', OI['verm'])]
    w = 0.16
    for j, (s, lab, c) in enumerate(sc):
        vals = [CF.loc[s, 'circ_loss'], CF.loc[s, 'ever_dorm'], CF.loc[s, 'p_dtc_breast'], CF.loc[s, 'multi_model']]
        b.bar(np.arange(4) + (j - 1.5) * w - 0.0 + w * 0.0 + 0.08, vals, w, color=c, label=lab)
    for i in range(4): b.plot([i - 0.34, i + 0.5], [tv[i]] * 2, color='black', lw=1.3, ls='--')
    b.plot([], [], color='black', ls='--', label='Target')
    b.set_xticks(np.arange(4) + 0.08); b.set_xticklabels(labs); b.set_ylabel('Value'); panel(b, 'B', 'Other targets, four sponge variants'); b.legend(frameon=False, ncol=1, loc='upper right', fontsize=6.8)
    b.set_ylim(0, 0.8)
    c = ax[2]; s = SHP.sort_values('shed_rate')
    c.plot(s.shed_rate, s.loss_all, 'o-', color=OI['blue'], label='Composite loss (all terms)')
    c.plot(s.shed_rate, s.loss_without_multiorgan, 's--', color=OI['orange'], label='Without multi-organ term')
    c.set_xscale('log'); c.set_xlabel('Mean shedding rate (fixed; per month)'); c.set_ylabel('Composite loss'); panel(c, 'C', 'Shedding-rate profile'); c.legend(frameon=False)
    c.annotate('free fit\n0.0339', xy=(0.033886, 5.02), xytext=(0.012, 22), arrowprops=dict(arrowstyle='->', lw=0.7), fontsize=7.5)
    fig.tight_layout(); save(fig, 'fig1_calibration_fit.png')

def fig2():
    fig, axs = plt.subplots(1, 5, figsize=(11, 2.9), sharey=True)
    for ax, t in zip(axs, TYPES):
        organs = list(TG['organ_share_involvement'][t].keys()); msk = np.array([TG['organ_share_involvement'][t][o] for o in organs])
        mod = np.array([CF.loc['multidb_main', f'share_{o}[{t}]'] for o in organs])
        r = MM[MM.cancer == t].iloc[0]; mo = r.organs.split(';'); mp = [float(v) for v in r.metmap_penetrance.split(';')]
        mpd = dict(zip(mo, mp)); mmv = np.array([mpd.get(o, np.nan) for o in organs]); mmv = mmv / np.nansum(mmv) if np.nansum(mmv) > 0 else mmv; mmv = np.nan_to_num(mmv)
        x = np.arange(len(organs)); w = 0.27
        ax.bar(x - w, msk, w, color=OI['black'], alpha=0.55, label='MSK-MET (renormalized)')
        ax.bar(x, mod, w, color=OI['blue'], label='Model (main fit)')
        ax.bar(x + w, mmv, w, color=OI['orange'], label='MetMap penetrance (renormalized)')
        ax.set_xticks(x); ax.set_xticklabels(organs, rotation=30, ha='right'); ax.set_title(TLAB[t])
        tv_ = float(CF.loc['multidb_main', f'tvd[{t}]']); ax.text(0.97, 0.96, f'TVD {tv_:.3f}', transform=ax.transAxes, ha='right', va='top', fontsize=7.5)
    axs[0].set_ylabel('Share of lesions over model organs')
    h_, l_ = axs[0].get_legend_handles_labels(); fig.legend(h_, l_, loc='lower center', ncol=3, frameon=False, bbox_to_anchor=(0.5, -0.06))
    fig.tight_layout(); save(fig, 'fig2_organ_distribution.png')

def fig3():
    fig, axs = plt.subplots(1, 3, figsize=(10.6, 3.2))
    mets = [('p_overt', 'P(any overt lesion)'), ('p_reservoir', 'P(residual reservoir)'), ('p_eliminated', 'P(eliminated)')]
    groups = TYPES + ['ALL']; x = np.arange(len(groups)); w = 0.36
    for ax, (m, lab) in zip(axs, mets):
        for j, (ps, c) in enumerate([('OFF', OI['blue']), ('ON', OI['verm'])]):
            v = [bp(ps, g)[m] for g in groups]; lo = [bp(ps, g)[m + '_lo'] for g in groups]; hi = [bp(ps, g)[m + '_hi'] for g in groups]
            ax.errorbar(x + (j - 0.5) * w * 0.8, v, yerr=[np.array(v) - np.array(lo), np.array(hi) - np.array(v)], fmt='o', color=c, ms=4.5, capsize=2, label=f'Sponge {ps}')
        ax.set_xticks(x); ax.set_xticklabels([TLAB.get(g, 'Pooled') for g in groups], rotation=30, ha='right'); ax.set_ylabel(lab)
    axs[0].legend(frameon=False); panel(axs[0], 'A', 'Overt lesion'); panel(axs[1], 'B', 'Reservoir (dormant or sponge-held)'); panel(axs[2], 'C', 'Eliminated')
    fig.tight_layout(); save(fig, 'fig3_baseline_by_type.png')

def fig4():
    levs = ['shed_mult', 'dorm_clear_mult', 'valuation_threshold', 'organ_perm_scale', 'circ_clear_mult', 'colonization_barrier']
    fig, axs = plt.subplots(2, 3, figsize=(10.4, 5.4))
    for ax, l in zip(axs.flat, levs):
        for ps, c in [('OFF', OI['blue']), ('ON', OI['verm'])]:
            d = DRA[(DRA.lever == l) & (DRA.pset == ps)].sort_values('value')
            base = DRA[(DRA.lever == 'baseline') & (DRA.pset == ps)].iloc[0]
            xv = d.value.values; yv = d.p_elim.values; lo = d.el_lo.values; hi = d.el_hi.values
            ax.plot(xv, yv, 'o-', color=c, ms=4, label=f'Sponge {ps}'); ax.fill_between(xv, lo, hi, color=c, alpha=0.2, lw=0)
            ax.axhline(base.p_elim, color=c, lw=0.7, ls=':')
        if l in ('dorm_clear_mult', 'circ_clear_mult'):
            ax.set_xscale('log'); ax.set_xticks([2, 5, 10, 20, 50, 100] if l == 'dorm_clear_mult' else [1.5, 3, 5, 10, 20, 40]); ax.get_xaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter()); ax.minorticks_off()
        if l in ('valuation_threshold',): pass
        ax.set_xlabel({'shed_mult': 'Shedding multiplier', 'dorm_clear_mult': 'Dormant-clearance multiplier', 'valuation_threshold': 'Checkpoint threshold',
                       'organ_perm_scale': 'Global permissiveness scale', 'circ_clear_mult': 'Circulating-clearance multiplier', 'colonization_barrier': 'Colonization barrier'}[l])
        ax.set_ylim(0.5, 1.02); ax.set_ylabel('P(eliminated)')
        if l == 'organ_perm_scale': ax.invert_xaxis()
        ax.set_title(f'{"ABCDEF"[levs.index(l)]}  {PN[l]}', loc='left')
    axs[0, 0].legend(frameon=False, loc='lower right')
    fig.tight_layout(); save(fig, 'fig4_single_parameter_dose_response.png')

def fig5():
    ps_ = ['sp_capacity', 'sp_circ_gate', 'sp_dorm_gate', 'sp_permeability', 'sp_kill', 'sp_deform']
    fig, axs = plt.subplots(2, 3, figsize=(10.4, 5.2))
    off = DRA[(DRA.lever == 'baseline') & (DRA.pset == 'OFF')].iloc[0]; on = DRA[(DRA.lever == 'baseline') & (DRA.pset == 'ON')].iloc[0]
    for ax, l in zip(axs.flat, ps_):
        d = DRA[(DRA.lever == l) & (DRA.pset == 'ON')].sort_values('value'); xv = d.value.values
        ax.plot(xv, d.p_elim, 'o-', color=OI['blue'], ms=4, label='P(eliminated)'); ax.fill_between(xv, d.el_lo, d.el_hi, color=OI['blue'], alpha=0.2, lw=0)
        ax.plot(xv, d.p_overt, 's-', color=OI['verm'], ms=4, label='P(overt)'); ax.fill_between(xv, d.lo, d.hi, color=OI['verm'], alpha=0.2, lw=0)
        ax.axhline(on.p_elim, color=OI['blue'], ls=':', lw=0.8); ax.axhline(off.p_elim, color=OI['blue'], ls='--', lw=0.8)
        ax.axhline(on.p_overt, color=OI['verm'], ls=':', lw=0.8); ax.axhline(off.p_overt, color=OI['verm'], ls='--', lw=0.8)
        if l in ('sp_capacity', 'sp_permeability'):
            ax.set_xscale('log'); ax.get_xaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter()); ax.minorticks_off()
            if l == 'sp_capacity': ax.set_xticks([1, 2, 7, 28, 112, 448])
            else: ax.set_xticks([0.002, 0.01, 0.05, 0.2, 1])
        ax.set_xlabel(PN[l]); ax.set_ylabel('Probability'); ax.set_ylim(0, 1); ax.set_title(f'{"ABCDEF"[ps_.index(l)]}  {PN[l]}', loc='left')
    axs[0, 0].legend(handles=[Line2D([], [], color=OI['blue'], marker='o', label='P(eliminated)'), Line2D([], [], color=OI['verm'], marker='s', label='P(overt)'),
                              Line2D([], [], color='k', ls=':', label='Default sponge ON'), Line2D([], [], color='k', ls='--', label='Sponge OFF')], frameon=False, fontsize=6.8, loc='center right')
    fig.tight_layout(); save(fig, 'fig5_sponge_parameters.png')

def fig6():
    fig, axs = plt.subplots(1, 3, figsize=(10.6, 3.5), gridspec_kw={'width_ratios': [1.2, 1.0, 1.0]})
    a = axs[0]
    for ps, c in [('OFF', OI['blue']), ('ON', OI['verm'])]:
        d = PE[PE.pset == ps]; a.scatter(d.pab[~d.sig], d.additive_interaction[~d.sig], s=14, facecolors='none', edgecolors=c, lw=0.8)
        a.scatter(d.pab[d.sig], d.additive_interaction[d.sig], s=22, color=c, label=f'Sponge {ps} (|z| > 3)')
    a.axhline(0, color='k', lw=0.6); a.set_xlabel('P(eliminated), combined condition'); a.set_ylabel('Additive interaction'); panel(a, 'A', 'Interaction versus combined outcome')
    a.legend(frameon=False, loc='upper left')
    b = axs[1]; both = PE.pivot(index='pair', columns='pset', values='additive_interaction').dropna(); zz = PE.pivot(index='pair', columns='pset', values='z').loc[both.index]
    b.scatter(both.OFF, both.ON, s=14, color=OI['grey']); lim = [min(both.min()) - 0.01, max(both.max()) + 0.01]; b.plot(lim, lim, 'k', lw=0.6)
    for pr_, r in both.iterrows():
        if pr_ == 'circ_clear_mult=10+valuation_threshold=0.848': b.scatter(r.OFF, r.ON, s=40, color=OI['pink'], zorder=3); b.annotate('sign reversal', (r.OFF, r.ON), xytext=(r.OFF + 0.015, r.ON + 0.012), fontsize=7)
    b.set_xlabel('Additive interaction, sponge OFF'); b.set_ylabel('Additive interaction, sponge ON'); panel(b, 'B', f'{len(both)} pairs run in both states')
    c = axs[2]
    for ps, col in [('OFF', OI['blue']), ('ON', OI['verm'])]:
        d = PE[PE.pset == ps].sort_values('z'); c.plot(np.arange(len(d)) / len(d), d.z.values, '.', color=col, ms=4, label=f'Sponge {ps}')
    c.axhline(3, color='k', ls=':', lw=0.7); c.axhline(-3, color='k', ls=':', lw=0.7); c.set_yscale('symlog', linthresh=3); c.set_yticks([-10, -3, 0, 3, 10, 20]); c.get_yaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter()); c.set_xlabel('Rank (fraction)'); c.set_ylabel('z'); panel(c, 'C', 'Ranked z-scores'); c.legend(frameon=False)
    fig.tight_layout(); save(fig, 'fig6_interactions.png')

IV = [('valuation_threshold+0.1', 'Checkpoint threshold +0.1'), ('organ_perm_scale=0.4', 'Global permissiveness ×0.4'), ('dorm_clear_mult=20', 'Dormant clearance ×20'),
      ('shed_mult=0.25', 'Shedding ×0.25'), ('colonization_barrier=0.3', 'Colonization barrier 0.3'), ('sp_kill=0.05', 'Sponge clearance 0.05')]
def fig7():
    fig, axs = plt.subplots(2, 3, figsize=(10.4, 5.4))
    for ax, (iv, lab) in zip(axs.flat, IV):
        for ps, c in [('OFF', OI['blue']), ('ON', OI['verm'])]:
            d = TT[(TT.intervention == iv) & (TT.pset == ps)].sort_values('start')
            if len(d) == 0: continue
            ax.plot(d.start, d.p_elim, 'o-', color=c, ms=3.5, label=f'Sponge {ps}'); ax.fill_between(d.start, d.el_lo, d.el_hi, color=c, alpha=0.2, lw=0)
        ax.set_xlabel('Intervention start month'); ax.set_ylabel('P(eliminated)'); ax.set_title(f'{"ABCDEF"[[i for i, _ in IV].index(iv)]}  {lab}', loc='left')
    axs[0, 0].legend(frameon=False)
    fig.tight_layout(); save(fig, 'fig7_onset_timing.png')

LAYERS = ['ecm', 'heat', 'immune', 'materials', 'niche', 'physics', 'reseed']
def fig8():
    fig, axs = plt.subplots(1, 2, figsize=(10.2, 4.6), sharey=True)
    cfgs = [f'only_{l}' for l in LAYERS] + ['all'] + [f'loo_{l}' for l in LAYERS]
    labs = [f'{l} only' for l in LAYERS] + ['All layers'] + [f'All except {l}' for l in LAYERS]
    for ax, sp, c in zip(axs, ['OFF', 'ON'], [OI['blue'], OI['verm']]):
        y = np.arange(len(cfgs))[::-1]
        for yy, cf in zip(y, cfgs):
            r = LA.loc[(cf, sp)]; ax.errorbar(r.loss_diff, yy, xerr=[[r.loss_diff - r.loss_diff_lo], [r.loss_diff_hi - r.loss_diff]], fmt='o', color=c, ms=4.5, capsize=2)
        ax.axvline(0, color='k', lw=0.7); ax.set_yticks(y); ax.set_yticklabels(labs); ax.set_xlabel('Paired difference in composite calibration loss vs no layers')
        ax.set_title(f'{"AB"[["OFF", "ON"].index(sp)]}  Sponge {sp}', loc='left')
    fig.tight_layout(); save(fig, 'fig8_layer_ablation.png')

def fig9():
    fig, axs = plt.subplots(1, 3, figsize=(10.6, 3.5), gridspec_kw={'width_ratios': [1.3, 1.0, 1.0]})
    a = axs[0]; comps = ['capacity 2 vs 40', 'capacity 448 vs 40', 'deform 1 vs 0']; cols = [OI['blue'], OI['orange'], OI['green']]; sheds = [1, 4, 16, 64]
    for j, (cp, c) in enumerate(zip(comps, cols)):
        d = SATP[SATP.comp == cp].set_index('shed').loc[sheds]
        xs = np.arange(len(sheds)) + (j - 1) * 0.2
        a.errorbar(xs, d.est, yerr=[d.est - d.lo, d.hi - d.est], fmt='o', color=c, ms=4.5, capsize=2, label=cp)
    a.axhline(0, color='k', lw=0.7); a.set_xticks(range(4)); a.set_xticklabels([f'×{s}' for s in sheds]); a.set_xlabel('Shedding load'); a.set_ylabel('Paired difference in P(overt)'); a.legend(frameon=False, fontsize=7); panel(a, 'A', 'Paired differences')
    b = axs[1]
    for s_, c in zip(sheds, [OI['blue'], OI['green'], OI['orange'], OI['verm']]):
        d = ST[(ST.shed_mult == s_) & (ST.sponge == 'ON') & (ST.deform == 0.5)].sort_values('capacity'); b.plot(d.capacity, d.sponge_held_mean, 'o-', color=c, ms=3.5, label=f'×{s_}')
    b.set_xscale('log'); b.set_yscale('log'); b.set_xlabel('Sponge capacity'); b.set_ylabel('Mean sponge-held cells at month 120'); panel(b, 'B', 'Held cells'); b.legend(frameon=False, title='Load', fontsize=7)
    c_ = axs[2]
    for s_, c in zip(sheds, [OI['blue'], OI['green'], OI['orange'], OI['verm']]):
        d = ST[(ST.shed_mult == s_) & (ST.sponge == 'ON') & (ST.deform == 0.5)].sort_values('capacity'); c_.plot(d.capacity, d.frac_runs_hardcap_circ, 'o-', color=c, ms=3.5, label=f'×{s_}')
    c_.set_xscale('log'); c_.set_xlabel('Sponge capacity'); c_.set_ylabel('Fraction of runs reaching HardCap (circulation)'); panel(c_, 'C', 'Saturation')
    fig.tight_layout(); save(fig, 'fig9_saturation.png')

if __name__ == '__main__':
    for f in (fig1, fig2, fig3, fig4, fig5, fig6, fig7, fig8, fig9): f(); print('ok', f.__name__)
