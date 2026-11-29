
# ------------------------------------------------------------------ derived quantities
import json as _json, glob as _glob, hashlib
from scipy.stats import spearmanr
CF = A.CF; CP = A.CP; TG = A.TG; SR = F['sr']
bp = A.bp; bd = A.bd
OFF = bp('OFF'); ON = bp('ON'); SDEF = bp('SDEF'); FIT = bp('FIT'); FILT = bp('FILTER')
OVN = A.OVN
def v3(model, col): return float(OVN.loc[model, col])
srow = lambda e: SR[SR.experiment == e].iloc[0]
def sgn(x, d=3): return f'{x + (1e-9 if x >= 0 else -1e-9):+.{d}f}'.replace('-', '−')
def ci_s(lo, hi, d=3): return f'({sgn(lo, d)}, {sgn(hi, d)})'
def cto(lo, hi, d=3): return f'{sgn(lo, d)} to {sgn(hi, d)}'
def ci_u(lo, hi, d=3): return f'({lo:.{d}f}–{hi:.{d}f})'
MODEL_HASH = hashlib.sha256(open('/workspace/oroboro-multidb-sim-v4/code/oro_cascade.py', 'rb').read()).hexdigest()
LAY = A.LA
def lay(cfg, sp, col): return float(LAY.loc[(cfg, sp), col])
dr = A.dr
pe = A.PE
def pe_row(pair, ps, met='p_eliminated'):
    x = A.PI[(A.PI.pair == pair) & (A.PI.pset == ps) & (A.PI.metric == met)]; return x.iloc[0]
SYN = pe_row('sp_circ_gate=0.0+valuation_threshold=0.848', 'ON')
REV = A.SREV.iloc[0]
npv = A.NPV; nc = A.NC
def npv_row(finding_start, comp):
    x = npv[npv.finding.str.startswith(finding_start) & (npv.comparison == comp)]; return x.iloc[0]
def flat(iv): return npv_row('onset dependence OFF minus ON', iv)
def onset(iv, st): return npv_row('onset dependence (paired)', f'{iv} [{st}]')
sat = A.SATP
def satrow(shed, comp): return sat[(sat.shed == shed) & (sat.comp == comp)].iloc[0]
# ceiling decomposition rows
CEIL = {iv: npv_row('efficacy ceiling', f'{iv} [ON]') for iv in ('dorm_clear_mult=100', 'valuation_threshold=0.948', 'dorm_clear_mult=20')}
# type ranking / external context
seer = pd.read_csv('/workspace/oroboro-multidb-sim-v4/data/targets/seer_stage_distribution.csv'); tcga = pd.read_csv('/workspace/oroboro-multidb-sim-v4/data/targets/tcga_mstage_nte.csv')
SEER_D = {'Prostate': 9, 'ER+ Breast': 6, 'Lung': 51, 'Melanoma': 5, 'Colorectal': 23}
assert list(seer.pct_distant) == [9, 6, 51, 5, 23]
TC = tcga[tcga['subset'].isin(['all'])].set_index('type')
mo = [bp('OFF', t).p_overt for t in TYPES]
rho_seer = spearmanr(mo, [SEER_D[t] for t in TYPES]).statistic; rho_nte = spearmanr(mo, [TC.loc[t, 'frac_new_tumor_event'] for t in TYPES]).statistic
assert abs(rho_seer - 0.6) < 1e-9 and abs(rho_nte - 0.6) < 1e-9, (rho_seer, rho_nte)
# co-occurrence validation (not a calibration target)
orr = []
for t in TYPES:
    for k, v in TG['cooccurrence_or'][t].items(): orr.append((t, k, v[0], v[1], v[2], float(CF.loc['multidb_main', f'OR_{k}[{t}]'])))
orr = pd.DataFrame(orr, columns=['t', 'pair', 'msk', 'lo', 'hi', 'model'])
or_n = len(orr); or_in = int(((orr.model >= orr.lo) & (orr.model <= orr.hi)).sum()); or_gt1 = int((orr.model > 1).sum()); or_msk_gt1 = int((orr.msk > 1).sum())
or_med_m = float(orr.model.median()); or_med_k = float(orr.msk.median()); or_rho = float(spearmanr(orr.msk, orr.model).statistic)
inc_rows = {t: (float(CF.loc['multidb_main', f'inc[{t}]']), *wil_p(float(CF.loc['multidb_main', f'inc[{t}]']), 20000)) for t in ['Prostate', 'ER+ Breast', 'Lung', 'Colorectal']}
INCT = A.INCT
n_prec = F['n_adapt_prec']; n_adapt = F['n_adapt_cond']
# preflight grouping
import re as _re, collections as _col
_pf = _col.Counter(); 
for l in open('/workspace/oroboro-multidb-sim-v4/data/preflight_status.txt'):
    m = _re.match(r'PASS\s+(\w[\w ]*?):', l)
    if m: _pf[m.group(1)] += 1
PF_N = sum(_pf.values())
# update-sequence log decomposition
def _norm(c):
    c = _re.sub(r'(multidb_\w+|sponge_\w+|sens_\w+|metmap_split|profile_shed[\d.]+|preflight_tiny)', '<S>', c); c = _re.sub(r'\d+ -> \d+', 'N -> M', c); c = _re.sub(r'iterate \d+', 'iterate N', c)
    c = _re.sub(r'parameter set \S+', 'parameter set <P>', c); return c
_us = [_json.loads(l) for l in open('/workspace/oroboro-multidb-sim-v4/data/update_sequence_log.jsonl')]
USC = _col.Counter(_norm(r['context']) for r in _us)
US_N = len(_us); US_UNDO = sum(bool(r['steps']['undo']['restore_exact']) for r in _us); US_AGAIN = sum(bool(r['steps']['do_it_again']['identical']) for r in _us)
US_CORR = sum(r['steps']['autocorrect']['n_corrections'] for r in _us); US_ERR = sum(r['steps']['autocorrect']['n_errors'] for r in _us)
US_VER = sum(bool(r['verified']) for r in _us); US_CHG = sum(bool(r['values_changed_by_routine']) for r in _us)
US_ITER = USC['calibrate <S> iterate N -> M']; US_SEL = USC['calibrate <S> select best iterate N for final evaluation']
assert US_N == 291 and US_UNDO == 291 and US_AGAIN == 291 and US_CORR == 2 and US_ERR == 1 and US_ITER + US_SEL == 136
ver = F['verify']['experiments']
VER_MAXDIFF = max(v[k] for v in ver.values() for k in v if k.startswith('max_abs_diff'))
VER_CONDS = sum(v['n_matched'] for v in ver.values())

# ================================================================== FRONT MATTER
C_ = WD_ALIGN_PARAGRAPH.CENTER
P(TITLE, bold=True, size=15, align=C_, space=4)
P(NAME, size=11.5, align=C_, space=1)
P('Manuscript prepared November 2026', italic=True, size=9.5, align=C_, space=10)
H('Abstract')
RP([('Background. ', True), ('Metastatic spread is inefficient: most disseminated cells are lost and a minority persist in a dormant state before outgrowth. Whether an explicit absorptive buffer for disseminated cells, and further domain layers, change the conclusions of a calibrated cascade model depends on calibration to public data and on the precision with which comparisons are made. Earlier runs of the same model established its dose–response behavior; this study builds on them and does not re-test it.', False)], space=3)
RP([('Methods. ', True), (f'An agent-based, discrete-time stochastic cascade model (120 monthly steps; five tumor types: prostate, ER+ breast, lung, melanoma, colorectal) with patient-level shedding heterogeneity was recalibrated from scratch in 16 scenarios to MSK-MET organ-involvement data and literature anchors, and compared with a MetMap supplement, metsDB, TCGA and SEER summaries. A switchable sponge (a saturable buffer with gated entry, permeability and deformable capacity) and seven optional domain layers were tested ON versus OFF. Comparisons were run with an adaptive stopping rule (seeds added until the 95% Wilson half-width was ≤ 0.01 for P(overt), P(reservoir) and P(eliminated)): {F["n_runs"] / 1e6:.2f} million runs in {F["n_cond"]} conditions. A preflight of all components was passed first, and every parameter update was passed through a six-step validated update sequence.', False)], space=3)
RP([('Results. ', True), (f'All {n_prec} of {n_adapt} adaptive conditions reached the precision target and none reached its run cap. All 16 calibrations reproduced the preceding run’s parameter files byte for byte (32 of 32 files). With the sponge ON, P(overt) was {pc(ON.p_overt)} (95% CI {cir(ON.p_overt_lo, ON.p_overt_hi)}) versus {pc(OFF.p_overt)} ({cir(OFF.p_overt_lo, OFF.p_overt_hi)}) with it OFF (paired difference {sgn(bd("ON", "p_overt")["diff"])}, 95% CI {cto(bd("ON", "p_overt").lo, bd("ON", "p_overt").hi)}), the reservoir rose by {bd("ON", "p_reservoir")["diff"]:.3f}, elimination fell by {abs(bd("ON", "p_eliminated")["diff"]) + 1e-9:.3f} and the median first overt lesion moved from month {int(OFF.first_overt_median)} to {int(ON.first_overt_median)}. The strongest single parameters downstream of shedding reached P(eliminated) of 0.72–0.76 with the sponge ON versus 0.86–1.00 OFF, and the sponge flattened the dependence on intervention start month. Combining a closed sponge circulation gate with a raised checkpoint threshold gave P(eliminated) {SYN.pab:.3f} (additive interaction {sgn(SYN.additive_interaction)}). Sponge capacity had a small effect (≤ 0.012 in P(overt)). With the sponge OFF, enabling all layers worsened the composite fit loss ({lay("all", "OFF", "loss"):.2f} versus {lay("none", "OFF", "loss"):.2f}; paired difference {sgn(lay("all", "OFF", "loss_diff"), 2)}, CI {cto(lay("all", "OFF", "loss_diff_lo"), lay("all", "OFF", "loss_diff_hi"), 2)}), mainly through the extracellular-matrix layer. {F["pe_sig"]} of {F["pe_n"]} pairwise elimination interactions had |z| > 3. The update sequence ran on all {US_N} updates and made no value correction outside its deliberate self-test.', False)], space=3)
RP([('Conclusions. ', True), ('At equal precision, the sponge lowers overt-lesion probability and delays onset but caps the achievable elimination, so conclusions about intervention benefit depend on whether such a buffer is present. The model reproduces the public data only partly (multi-organ spread and co-occurrence are underfit), the layers are untuned overlays, and all conclusions are conditional on a toy model. No clinical claims are made.', False)], space=6)
RP([('Keywords: ', True), ('metastasis; dormancy; disseminated tumor cells; organotropism; agent-based model; stochastic simulation; adaptive precision; model calibration; reproducibility; mathematical oncology', False)], space=8)

# ================================================================== 1. INTRODUCTION
H('1. Introduction')
P(f'Metastasis is commonly decomposed into release of cells from a primary tumor, survival in the circulation, arrest and establishment in a distant organ, a period of dormancy of variable length, and outgrowth {C("chambers","massague","lambert")}. Three quantitative regularities recur in experimental and clinical data. First, the process is inefficient: in an intraportal injection model, 82.1% of injected melanoma cells extravasated, yet only 0.018% formed macroscopic tumors after 13 days, and 36.1% persisted as solitary non-proliferating cells {C("luzzi")}. Second, disseminated cells can persist for long periods: bone-marrow micrometastasis was detected in 30.6% of 4,703 patients with stage I–III breast cancer {C("braun")}, circulating tumor cells were detected 7–22 years after mastectomy in a selected series {C("meng")}, and distant recurrence in ER-positive breast cancer continues at a steady rate between years 5 and 20 {C("pan")}. Third, tumor types differ in the organs in which overt metastases are recorded {C("nguyen","rii18")}.')
P(f'Mechanistic mathematical models are used to ask which stage of this cascade most strongly shapes the overall burden of disseminated disease {C("altrock","aguirre")}. Two issues limit what such models can say. The first is calibration: cohort data typically constrain the cumulative incidence of overt disease and the distribution of involved organs, whereas stage-specific quantities such as shedding rate, per-cell colonization efficiency and clearance rates enter through products that cohort data cannot separate. The second is precision: conclusions about interventions are drawn from comparisons between simulated conditions, and a difference that is small relative to Monte Carlo error cannot be distinguished from none. A fixed number of simulated runs per condition gives very different precision for different quantities, so a conclusion of “no effect” at one sample size may reverse at another.')
P(f'This study reports a complete rerun of a stochastic cascade model, with all calibrations and all simulation sets redone from scratch against targets rebuilt from raw public files, and with comparisons carried out to a prespecified precision. The study builds on results from earlier runs of the same model (a hand-set parameterization and a calibration to cumulative-incidence data, which established the dose–response behavior of the model parameters). Those results are inputs here and are not re-tested. The questions are: (i) whether switching a saturable absorptive buffer (the “sponge”) ON or OFF changes outcomes, and by how much, when every comparison is measured at equal precision; (ii) how seven optional domain layers (materials, physics, heat transfer, immune surveillance, stromal niche, extracellular matrix and secondary seeding) change the fit to public data and the outcomes, and whether they do so with the sponge OFF as well as ON; (iii) how robust the fits to public data are to the choice of calibration scenario and data source; (iv) whether a validated six-step update sequence applied to every parameter update changes any result; and (v) which conclusions of the preceding run (v3) are reproduced and which are revised.')
