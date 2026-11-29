"""Independent check: recompute condition summaries from the per-run records and compare with the stored summaries (v4 rerun)."""
import pandas as pd, numpy as np, json, glob, os
D = '/workspace/oroboro-multidb-sim-v4/data/sweep/'
out = {'experiments': {}}
tot_runs = 0; max_diff_all = 0.0
for f in sorted(glob.glob(D + 'raw_*.csv.gz')):
    name = os.path.basename(f)[4:-7]
    raw = pd.read_csv(f); S = pd.read_csv(D + f'summary_{name}.csv')
    raw['reservoir'] = (raw.dorm_alive + raw.sponge_alive) > 0
    raw['elim'] = (raw.overt == 0) & (raw.dorm_alive == 0) & (raw.sponge_alive == 0)
    g = raw.groupby('condition')
    agg = pd.DataFrame({'runs': g.size(), 'p_overt': g.overt.apply(lambda x: (x > 0).mean()), 'p_dorm': g.dorm_alive.apply(lambda x: (x > 0).mean()),
                        'p_res': g.reservoir.mean(), 'p_elim': g.elim.mean(), 'shed': g.shed.mean()}).reset_index()
    m = S.merge(agg, on='condition')
    d = {'n_runs_raw': int(len(raw)), 'n_conditions_summary': int(len(S)), 'n_matched': int(len(m)),
         'runs_diff_max': int((m.runs_x - m.runs_y).abs().max())}
    for a, b in [('p_overt_any', 'p_overt'), ('p_dorm_any', 'p_dorm'), ('p_reservoir_any', 'p_res'), ('p_eliminated', 'p_elim'), ('shed_mean', 'shed')]:
        d[f'max_abs_diff[{a}]'] = float((m[a] - m[b]).abs().max())
    d['flags_false'] = int((~(raw.census_ok & raw.levy_ok & raw.consensus_ok & raw.sponge_ok)).sum())
    d['levy_eq_event_weights_violations'] = None
    d['recon_checked'] = int(S.recon_checked.sum()); d['recon_inconsistent'] = int(S.recon_inconsistent.sum())
    d['observer_checked'] = int(S.observer_checked.sum()); d['observer_mismatch'] = int(S.observer_mismatch.sum())
    if 'adaptive' in S and S.adaptive.astype(str).str.lower().eq('true').any():
        A = S[S.adaptive.astype(str).str.lower() == 'true']
        d['adaptive_conditions'] = int(len(A)); d['stop_reason_counts'] = A.stop_reason.value_counts().to_dict(); d['max_hw'] = float(A.max_hw.max())
        # recomputed half-width from raw per-run records at the final seed count (Wilson)
        z = 1.959964
        def hw(p, n): return z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
        m['hw_re'] = np.maximum.reduce([hw(m.p_overt, m.runs_x), hw(m.p_res, m.runs_x), hw(m.p_elim, m.runs_x)])
        d['max_hw_recomputed_pooled'] = float(m[m.condition.isin(A.condition)].hw_re.max())
    out['experiments'][name] = d; tot_runs += len(raw)
    print(name, d, flush=True)
out['total_runs_raw'] = int(tot_runs)
json.dump(out, open('verify_raw_v5.json', 'w'), indent=1)
