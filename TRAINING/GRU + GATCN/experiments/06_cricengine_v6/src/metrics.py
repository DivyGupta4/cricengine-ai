import numpy as np
from scipy.stats import pearsonr, spearmanr, kendalltau


def ndcg_at_k(y_true, y_score, k=11):
    order = np.argsort(-y_score)[:k]
    gains = np.maximum(0.0, y_true[order])
    discounts = 1.0 / np.log2(np.arange(len(order)) + 2.0)
    dcg = float(np.sum(gains * discounts))
    ideal_order = np.argsort(-y_true)[:k]
    ideal_gains = np.maximum(0.0, y_true[ideal_order])
    ideal_dcg = float(np.sum(ideal_gains * discounts[:len(ideal_order)]))
    return (dcg / ideal_dcg) if ideal_dcg > 1e-9 else 1.0


def compute_comprehensive_metrics(preds_dict, trues_dict, format_ids, match_ptr):
    """
    Computes full statistical + ranking metrics per format (Test, ODI, T20) and Overall:
    - Runs: MAE, RMSE, R2, MedAE, P90AE, Pearson r, Spearman rho, +/-5r, +/-10r, +/-15r
    - Wkts: MAE, RMSE, R2, MedAE, P90AE, Pearson r, Spearman rho, +/-0.5w, +/-1.0w
    - Match Ranking (per match across 22 players): Spearman, Kendall, Top-11 Overlap, NDCG@11
    """
    pr, pw, prat = preds_dict["runs"], preds_dict["wkts"], preds_dict["rating"]
    tr, tw, trat = trues_dict["runs"], trues_dict["wkts"], trues_dict["rating"]
    pred_val = pr + 20.0 * pw
    true_val = tr + 20.0 * tw

    fmt_map = {0: "Test", 1: "ODI", 2: "T20"}
    out = {}

    for scope in ["Test", "ODI", "T20", "Overall"]:
        if scope == "Overall":
            mask = np.ones(len(pr), dtype=bool)
        else:
            fid = [k for k, v in fmt_map.items() if v == scope][0]
            mask = (format_ids == fid)

        if not mask.any():
            continue

        p_r, t_r = pr[mask], tr[mask]
        p_w, t_w = pw[mask], tw[mask]
        err_r = np.abs(p_r - t_r)
        err_w = np.abs(p_w - t_w)

        def safe_corr(fn, a, b):
            if np.std(a) < 1e-8 or np.std(b) < 1e-8:
                return 0.0
            v = fn(a, b)[0]
            return 0.0 if np.isnan(v) else float(v)

        def r2(y_t, y_p):
            ss_res = np.sum((y_t - y_p) ** 2)
            ss_tot = np.sum((y_t - np.mean(y_t)) ** 2)
            return float(1.0 - ss_res / (ss_tot + 1e-9))

        # Per-match ranking quality
        sp_list, kt_list, top11_list, ndcg_list = [], [], [], []
        for s, e in match_ptr:
            if scope != "Overall" and format_ids[s] != fid:
                continue
            if e - s < 12:
                continue
            pv = pred_val[s:e]
            tv = true_val[s:e]
            if np.std(tv) > 1e-6 and np.std(pv) > 1e-6:
                sp_list.append(safe_corr(spearmanr, tv, pv))
                kt_list.append(safe_corr(kendalltau, tv, pv))
            top_p = set(np.argsort(-pv)[:11].tolist())
            top_t = set(np.argsort(-tv)[:11].tolist())
            top11_list.append(len(top_p & top_t) / 11.0 * 100.0)
            ndcg_list.append(ndcg_at_k(tv, pv, k=11))

        out[scope] = {
            "n_rows": int(mask.sum()),
            "runs_mae": float(np.mean(err_r)),
            "runs_rmse": float(np.sqrt(np.mean((p_r - t_r) ** 2))),
            "runs_r2": r2(t_r, p_r),
            "runs_medae": float(np.median(err_r)),
            "runs_p90ae": float(np.percentile(err_r, 90)),
            "runs_pearson_r": safe_corr(pearsonr, t_r, p_r),
            "runs_spearman_rho": safe_corr(spearmanr, t_r, p_r),
            "runs_acc_pm5": float((err_r <= 5.0).mean() * 100.0),
            "runs_acc_pm10": float((err_r <= 10.0).mean() * 100.0),
            "runs_acc_pm15": float((err_r <= 15.0).mean() * 100.0),
            "wkts_mae": float(np.mean(err_w)),
            "wkts_rmse": float(np.sqrt(np.mean((p_w - t_w) ** 2))),
            "wkts_r2": r2(t_w, p_w),
            "wkts_medae": float(np.median(err_w)),
            "wkts_p90ae": float(np.percentile(err_w, 90)),
            "wkts_pearson_r": safe_corr(pearsonr, t_w, p_w),
            "wkts_spearman_rho": safe_corr(spearmanr, t_w, p_w),
            "wkts_acc_pm05": float((err_w <= 0.5).mean() * 100.0),
            "wkts_acc_pm10": float((err_w <= 1.0).mean() * 100.0),
            "rating_pearson_r": safe_corr(pearsonr, trat[mask], prat[mask]),
            "match_rank_spearman": float(np.mean(sp_list)) if sp_list else 0.0,
            "match_rank_kendall": float(np.mean(kt_list)) if kt_list else 0.0,
            "match_top11_overlap_pct": float(np.mean(top11_list)) if top11_list else 0.0,
            "match_ndcg_at_11": float(np.mean(ndcg_list)) if ndcg_list else 0.0,
        }
    return out
