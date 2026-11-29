"""Independent check: recompute condition summaries from the per-run records and compare with the stored summaries."""
import pandas as pd, numpy as np, json
D = '/workspace/oroboro-datagrounded-sim/data/'
raw = pd.read_csv(D + 'COMBINED_all_runs_raw.csv.gz')
S = pd.read_csv(D + 'COMBINED_all_condition_summaries_with_targets.csv')
out = {}
out['n_runs'] = int(len(raw))
out['conservation_violations'] = int(((raw.shed - (raw.cleared + raw.lost_failed_seeding + raw.circ_alive + raw.dorm_alive + raw.overt)) != 0).sum())
out['overt_split_violations'] = int(((raw.overt - raw.overt_preferred - raw.overt_other) != 0).sum())
out['flags_false'] = int((~(raw.census_ok & raw.levy_ok & raw.consensus_ok)).sum())
out['levy_eq_event_weights_violations'] = int((np.abs(raw.levy - (raw.ev_clear*1 + raw.ev_detach*7 + raw.ev_fail*2 + raw.ev_colonize*14 + raw.ev_exit*4)) > 1e-9).sum())
g = raw.groupby(['experiment', 'condition'])
agg = g.agg(runs=('k', 'size'), shed_mean=('shed', 'mean'), dorm_mean=('dorm_alive', 'mean'), overt_mean=('overt', 'mean'),
            p_overt=('overt', lambda x: (x > 0).mean()), p_dorm=('dorm_alive', lambda x: (x > 0).mean())).reset_index()
raw['elim'] = (raw.overt == 0) & (raw.dorm_alive == 0)
agg['p_elim'] = g['elim'].mean().values if False else raw.groupby(['experiment', 'condition']).elim.mean().values
m = S.merge(agg, on=['experiment', 'condition'])
out['conditions_matched'] = int(len(m)); out['conditions_in_summary'] = int(len(S))
for a, b in [('shed_mean_x', 'shed_mean_y'), ('dorm_alive_mean', 'dorm_mean'), ('overt_mean_x', 'overt_mean_y'), ('p_overt_any', 'p_overt'), ('p_dorm_any', 'p_dorm'), ('p_eliminated', 'p_elim')]:
    if a not in m.columns: a = a.replace('_x', ''); 
    out[f'max_abs_diff[{a}]'] = float(np.abs(m[a] - m[b]).max())
# paired seeds: same (cancer,k) -> same seed in every condition
out['seed_sets_identical_across_conditions'] = bool(raw.groupby(['experiment', 'condition']).apply(lambda d: tuple(sorted(zip(d.cancer, d.seed)))).nunique() == 1)
out['unique_condition_labels'] = int(S.condition.nunique())
out['recon_checked_total'] = int(S.recon_runs_checked.sum()); out['recon_inconsistent_total'] = int(S.recon_inconsistent.sum())
json.dump(out, open('verify_raw_v4.json', 'w'), indent=1); print(json.dumps(out, indent=1))
