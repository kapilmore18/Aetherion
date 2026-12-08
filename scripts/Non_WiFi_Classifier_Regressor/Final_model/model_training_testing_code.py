# pipeline_all_in_one_cf_bw_bw_and_classify_regress_merged.py
"""
Unified pipeline (merged, fixed CF behavior):
 - Robust CSV parsing (int/float header freqs)
 - Master feature builder with PSD, spectral stats, Zigbee-specific + sub-bin features
 - Multi-label interference classification (Zigbee / BLE / Microwave)
 - Conditional DUTY regressors (only when flag=1)
 - CF regressors (Zigbee_CF, BLE_CF, Mic_CF) using SUB-BIN ESTIMATED CF (not CSV)
 - BW regressors (Zigbee_BW, BLE_BW, Mic_BW) using TRUE CSV BW where available
 - Per-target selectors & scalers; stronger RF + HGB ensembles
 - Diagnostics: per-sample prediction CSVs, saved joblib artifacts
"""

import os
import re
import json
import math
import numpy as np
import pandas as pd
from tqdm import tqdm
import joblib
import warnings

warnings.filterwarnings("ignore")

from sklearn.model_selection import train_test_split, RandomizedSearchCV
from sklearn.ensemble import (
    RandomForestClassifier,
    RandomForestRegressor,
    HistGradientBoostingClassifier,
    HistGradientBoostingRegressor,
)
from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics import (
    f1_score,
    classification_report,
    hamming_loss,
    mean_absolute_error,
    mean_squared_error,
    r2_score,
    confusion_matrix,
)
from sklearn.preprocessing import StandardScaler
from sklearn.feature_selection import SelectFromModel

# ---------------- CONFIG ----------------
DATA_DIR = r"C:/Users/Pankaj/Desktop/shared"   # <- dataset root; change accordingly
FILE_PATTERN = r"sample_\d{5}\.csv$"
NFFT = 64
ROWS_PER_CSV = 1250

# CSV column indices (0-based); adjust if your CSV layout differs
COL_ZIG = 64
COL_BLE = 65
COL_MIC = 66
COL_TYPE = 67
COL_ZDUTY = 68
COL_BDUTY = 69
COL_MDUTY = 70
# Optional CF/BW columns (dataset layout)
COL_ZIG_CF = 71
COL_ZIG_BW = 72
COL_BLE_CF = 73
COL_BLE_BW = 74
COL_MIC_CF = 75
COL_MIC_BW = 76

MODEL_OUT_DIR = os.path.join(DATA_DIR, "Final_model")  # The name of the foldder where the model gets saved
os.makedirs(MODEL_OUT_DIR, exist_ok=True)
CFBW_OUT_DIR = os.path.join(MODEL_OUT_DIR, "cf_bw")
os.makedirs(CFBW_OUT_DIR, exist_ok=True)

RANDOM_STATE = 42
OVERSAMPLE_MINORITY = True
TARGET_MIN_SAMPLES = 800          # baseline oversample target
QUICK_SEARCH = False
REGRESSOR_ENS = True
RANDOM_SEARCH_ITERS = 24

# CF/BW conversion assumptions (if CSV header freqs are absent)
ASSUMED_SPAN_HZ = 80e6
FC_CENTER_HZ = 2.437e9

# ---------- IO helpers ----------
def list_csv_files(data_dir, pattern):
    return sorted([f for f in os.listdir(data_dir) if re.match(pattern, f)])

def read_validate_csv(path):
    """
    Robust CSV reader:
      - tries to parse first row as numeric bin freqs (ints or floats)
      - returns df (values), header_freqs (list or None), err (or None)
    """
    try:
        with open(path, "r") as fh:
            first = fh.readline().strip()
        parts = re.split(r"[,\t]+", first.strip())
        header_freqs = None

        # try parse header as numeric (ints or floats)
        if len(parts) >= NFFT:
            parsed = []
            ok = True
            for p in parts[:NFFT]:
                try:
                    parsed.append(float(p.strip()))
                except Exception:
                    ok = False
                    break
            if ok:
                header_freqs = parsed
                df = pd.read_csv(path, header=None, skiprows=[0])
            else:
                df = pd.read_csv(path, header=None)
        else:
            df = pd.read_csv(path, header=None)
    except Exception as e:
        return None, None, f"read_err:{e}"

    # require up to MDUTY minimally (CF/BW optional)
    required_cols = COL_MDUTY + 1
    if df.shape[1] < required_cols:
        return None, header_freqs, f"bad_cols:{df.shape[1]}"

    # keep at least PSD + label columns; CF/BW kept if present
    df = df.iloc[:, : max(df.shape[1], NFFT)].copy()

    try:
        df.iloc[:, :NFFT] = df.iloc[:, :NFFT].apply(pd.to_numeric, errors="coerce")
        numeric_label_cols = [COL_ZIG, COL_BLE, COL_MIC, COL_ZDUTY, COL_BDUTY, COL_MDUTY]
        numeric_label_cols = [c for c in numeric_label_cols if c < df.shape[1]]
        if numeric_label_cols:
            df.iloc[:, numeric_label_cols] = df.iloc[:, numeric_label_cols].apply(
                pd.to_numeric, errors="coerce"
            )
    except Exception as e:
        return None, header_freqs, f"convert_failed:{e}"

    if df.iloc[:, :NFFT].isnull().values.any():
        return None, header_freqs, "nan_in_psd"

    if df.shape[0] != ROWS_PER_CSV:
        return None, header_freqs, f"bad_rows:{df.shape[0]}"

    try:
        if df.iloc[0, COL_ZIG : COL_MIC + 1].isnull().any():
            return None, header_freqs, "nan_in_flags"
    except Exception:
        return None, header_freqs, "flags_index_error"

    return df, header_freqs, None

# ---------- spectral helpers ----------
def db_to_lin(x_db):
    return (10 ** (x_db / 10.0)).clip(min=1e-12)

def spectral_centroid_lin(psd_lin, freqs=None):
    mags = psd_lin.astype(float)
    if freqs is None:
        freqs = np.arange(len(mags), dtype=float)
    denom = mags.sum() + 1e-12
    return float((mags * freqs).sum() / denom)

def spectral_moments_lin(psd_lin):
    p = psd_lin.astype(float)
    p = p / (p.sum() + 1e-12)
    bins = np.arange(len(p))
    mu = (bins * p).sum()
    var = ((bins - mu) ** 2 * p).sum()
    std = math.sqrt(var + 1e-12)
    skew = ((bins - mu) ** 3 * p).sum() / ((std ** 3) + 1e-12)
    kurt = ((bins - mu) ** 4 * p).sum() / ((std ** 4) + 1e-12)
    return mu, std, skew, kurt

def spectral_entropy_lin(psd_lin):
    p = psd_lin.astype(float)
    p = p / (p.sum() + 1e-12)
    ent = -(p * np.log2(p + 1e-12)).sum()
    return float(ent)

def count_peaks_lin(psd_lin, thr_sigma=2.0):
    m = float(psd_lin.mean())
    s = float(psd_lin.std())
    thr = m + thr_sigma * (s + 1e-12)
    return int((psd_lin > thr).sum())

def top_bin_ratio(psd_lin, top_k=5):
    sorted_idx = np.argsort(psd_lin)[::-1]
    top1 = psd_lin[sorted_idx[0]]
    topk_mean = psd_lin[sorted_idx[:top_k]].mean()
    return float(top1 / (topk_mean + 1e-12))

# ---------- sub-bin & narrowband helpers ----------
def parabolic_peak_interpolation(psd_db):
    psd_db = np.asarray(psd_db, dtype=float)
    N = len(psd_db)
    k = int(np.argmax(psd_db))
    if k == 0 or k == N - 1:
        return float(k), float(psd_db[k])
    y1, y2, y3 = psd_db[k - 1], psd_db[k], psd_db[k + 1]
    denom = y1 - 2 * y2 + y3
    if abs(denom) < 1e-12:
        return float(k), float(psd_db[k])
    delta = 0.5 * (y1 - y3) / denom
    frac_idx = k + delta
    peak_est = y2 - 0.25 * (y1 - y3) * delta
    return float(frac_idx), float(peak_est)

def weighted_centroid(psd_lin, half_width_bins=3):
    psd_lin = np.asarray(psd_lin, dtype=float)
    N = len(psd_lin)
    k = int(np.argmax(psd_lin))
    lo = max(0, k - half_width_bins)
    hi = min(N - 1, k + half_width_bins)
    weights = psd_lin[lo : hi + 1]
    window = np.arange(lo, hi + 1)
    if weights.sum() == 0:
        return float(k)
    return float((window * weights).sum() / weights.sum())

def bw_estimate_from_psd(psd_db, bin_hz, thr_db_offset=-3.0):
    psd_db = np.asarray(psd_db, dtype=float)
    N = len(psd_db)
    peak_idx = int(np.argmax(psd_db))
    peak_db = psd_db[peak_idx]
    level = peak_db + thr_db_offset

    # left edge
    left = peak_idx
    while left > 0 and psd_db[left] >= level:
        left -= 1
    if left == peak_idx:
        left_edge_frac = float(peak_idx)
    else:
        yL, yR = psd_db[left], psd_db[left + 1]
        left_edge_frac = (
            left + (level - yL) / (yR - yL) if (yR - yL) != 0 else float(left)
        )

    # right edge
    right = peak_idx
    while right < N - 1 and psd_db[right] >= level:
        right += 1
    if right == peak_idx:
        right_edge_frac = float(peak_idx)
    else:
        yL, yR = psd_db[right - 1], psd_db[right]
        right_edge_frac = (
            (right - 1) + (level - yL) / (yR - yL) if (yR - yL) != 0 else float(right)
        )

    bw_bins = max(0.0, right_edge_frac - left_edge_frac)
    return float(bw_bins)

# ---------- Zigbee-specific helpers ----------
def zig_peak_prominence(psd_db):
    k = int(np.argmax(psd_db))
    lo = max(0, k - 3)
    hi = min(len(psd_db) - 1, k + 3)
    local_med = np.median(psd_db[lo : hi + 1])
    return float(psd_db[k] - local_med)

def zig_top_neighbor_ratio(psd_lin):
    idx = int(np.argmax(psd_lin))
    left = psd_lin[idx - 1] if idx - 1 >= 0 else psd_lin[idx]
    right = psd_lin[idx + 1] if idx + 1 < len(psd_lin) else psd_lin[idx]
    denom = (left + right) / 2.0 + 1e-12
    return float(psd_lin[idx] / denom)

def zig_row_peak_variability(pxx_lin_rows):
    top_idxs = np.argmax(pxx_lin_rows, axis=1)
    return float(np.unique(top_idxs).size)

def zig_spectral_slope(psd_db):
    x = np.arange(len(psd_db))
    y = psd_db
    A = np.vstack([x, np.ones_like(x)]).T
    try:
        m, c = np.linalg.lstsq(A, y, rcond=None)[0]
        return float(m)
    except Exception:
        return 0.0

def zig_spectral_flatness(psd_lin):
    g = np.exp(np.mean(np.log(psd_lin + 1e-12)))
    a = np.mean(psd_lin + 1e-12)
    return float(g / (a + 1e-12))

# ------------- Master dataframe builder (rich features) -------------
def build_master_df():
    files = list_csv_files(DATA_DIR, FILE_PATTERN)
    print(f"Found {len(files)} files in {DATA_DIR}")
    sessions = []
    skipped = []
    header_freqs_global = None

    for fname in tqdm(files, desc="Loading CSVs"):
        path = os.path.join(DATA_DIR, fname)
        df, header_freqs, err = read_validate_csv(path)
        if df is None:
            skipped.append((fname, err))
            continue

        if header_freqs_global is None and header_freqs is not None:
            header_freqs_global = header_freqs

        pxx_dB = df.iloc[:, :NFFT].values            # rows x bins (dB)
        pxx_lin_rows = db_to_lin(pxx_dB)             # linear power

        # per-bin aggregates
        mean_psd = pxx_lin_rows.mean(axis=0)
        max_psd = pxx_lin_rows.max(axis=0)
        std_psd = pxx_lin_rows.std(axis=0)
        p80 = np.quantile(pxx_lin_rows, 0.80, axis=0)
        p90 = np.quantile(pxx_lin_rows, 0.90, axis=0)
        p99 = np.quantile(pxx_lin_rows, 0.99, axis=0)

        feat = {}

        # core per-bin aggregates
        for i in range(NFFT):
            feat[f"{i}_mean"] = float(mean_psd[i])
            feat[f"{i}_max"] = float(max_psd[i])
            feat[f"{i}_std"] = float(std_psd[i])
            feat[f"{i}_p80"] = float(p80[i])
            feat[f"{i}_p90"] = float(p90[i])
            feat[f"{i}_p99"] = float(p99[i])

        # frequencies & bin_hz for any Hz-domain features
        if header_freqs is not None and len(header_freqs) >= 2:
            freqs = np.array(header_freqs, dtype=float)
            bin_hz = float(freqs[1] - freqs[0])
        else:
            freqs = None
            bin_hz = ASSUMED_SPAN_HZ / float(NFFT)

        # spectral scalars
        feat["spec_centroid"] = spectral_centroid_lin(
            mean_psd, freqs if freqs is not None else np.arange(NFFT)
        )
        mu, sdev, skew, kurt = spectral_moments_lin(mean_psd)
        feat["spec_mu_bin"] = mu
        feat["spec_std_bin"] = sdev
        feat["spec_skew_bin"] = skew
        feat["spec_kurt_bin"] = kurt
        feat["spec_entropy"] = spectral_entropy_lin(mean_psd)
        feat["top_bin_ratio"] = top_bin_ratio(mean_psd, top_k=5)
        feat["peak_count_mean"] = count_peaks_lin(mean_psd, thr_sigma=2.0)
        feat["energy_spread"] = float(mean_psd.max() / (mean_psd.min() + 1e-12))

        par_mask = mean_psd > np.quantile(mean_psd, 0.1)
        if par_mask.any():
            par_ratio = max_psd[par_mask] / (mean_psd[par_mask] + 1e-12)
            feat["mean_par_ratio"] = float(par_ratio.mean())
            feat["max_par_ratio"] = float(par_ratio.max())
        else:
            feat["mean_par_ratio"] = 0.0
            feat["max_par_ratio"] = 0.0

        feat["p99_mean"] = float(p99.mean())
        feat["p99_max"] = float(p99.max())

        # row-level stats
        freqs_for_rows = freqs if freqs is not None else np.arange(NFFT)
        row_centroids = np.array(
            [spectral_centroid_lin(r, freqs_for_rows) for r in pxx_lin_rows]
        )
        row_peaks = np.array([count_peaks_lin(r, 2.0) for r in pxx_lin_rows])
        feat["row_centroid_mean"] = float(row_centroids.mean())
        feat["row_centroid_std"] = float(row_centroids.std())
        feat["row_centroid_p25"] = float(np.percentile(row_centroids, 25))
        feat["row_centroid_p50"] = float(np.percentile(row_centroids, 50))
        feat["row_centroid_p75"] = float(np.percentile(row_centroids, 75))
        feat["row_peakcount_mean"] = float(row_peaks.mean())
        feat["row_peakcount_std"] = float(row_peaks.std())
        feat["row_peakcount_p50"] = float(np.percentile(row_peaks, 50))

        # coarse band ratios
        b1 = mean_psd[0:21].sum()
        b2 = mean_psd[21:43].sum()
        b3 = mean_psd[43:64].sum()
        tot = b1 + b2 + b3 + 1e-12
        feat["band1_ratio"] = b1 / tot
        feat["band2_ratio"] = b2 / tot
        feat["band3_ratio"] = b3 / tot

        perc_95 = np.percentile(pxx_lin_rows, 95, axis=0)
        feat["p95_mean"] = float(perc_95.mean())
        feat["p95_max"] = float(perc_95.max())

        # Zigbee-specific & sub-bin features
        mean_psd_db = 10.0 * np.log10(mean_psd + 1e-12)
        feat["zig_peak_prom"] = zig_peak_prominence(mean_psd_db)
        feat["zig_top_neigh_ratio"] = zig_top_neighbor_ratio(mean_psd)
        feat["zig_row_peak_variety"] = zig_row_peak_variability(pxx_lin_rows)
        feat["zig_slope_db_per_bin"] = zig_spectral_slope(mean_psd_db)
        feat["zig_flatness"] = zig_spectral_flatness(mean_psd)
        feat["zig_bw_bins_3db"] = bw_estimate_from_psd(
            mean_psd_db, bin_hz=1.0, thr_db_offset=-3.0
        )

        frac_idx_peak, peak_db_est = parabolic_peak_interpolation(mean_psd_db)
        feat["zig_peak_bin_frac"] = float(frac_idx_peak)
        feat["zig_peak_db_est"] = float(peak_db_est)
        centroid_frac = weighted_centroid(mean_psd, half_width_bins=3)
        feat["zig_centroid_bin_frac"] = float(centroid_frac)

        topk_idx = np.argsort(mean_psd)[-5:][::-1]
        feat["zig_top1_bin"] = float(topk_idx[0])
        feat["zig_top2_bin"] = float(topk_idx[1])
        feat["zig_top3_bin"] = float(topk_idx[2])
        feat["zig_topk_mean_ratio"] = float(
            mean_psd[topk_idx].mean() / (mean_psd.mean() + 1e-12)
        )

        per_row_top_power = pxx_lin_rows.max(axis=1)
        frac_rows_with_peak = float(
            (per_row_top_power > (np.median(per_row_top_power) + np.std(per_row_top_power))).mean()
        )
        feat["zig_frac_rows_peak"] = frac_rows_with_peak

        idx_peak = int(np.argmax(mean_psd))
        neighborhood = mean_psd[max(0, idx_peak - 1) : min(NFFT, idx_peak + 2)]
        feat["zig_neigh_contrast"] = float(
            mean_psd[idx_peak] / (neighborhood.mean() + 1e-12)
        )

        # NEW zig features: kurtosis and sub-bin energy ratio
        try:
            per_row_db = 10.0 * np.log10(pxx_lin_rows + 1e-12)
            kurt_by_row = pd.DataFrame(per_row_db).kurtosis(axis=1)
            feat["zig_row_kurtosis_mean"] = float(kurt_by_row.mean())
        except Exception:
            feat["zig_row_kurtosis_mean"] = 0.0

        try:
            top1 = int(max(0, min(NFFT - 1, int(feat["zig_top1_bin"]))))
            lo = max(0, top1 - 1)
            hi = min(NFFT, top1 + 2)
            sub_energy = mean_psd[lo:hi].sum()
            feat["zig_subbin_energy_ratio"] = float(
                sub_energy / (mean_psd.mean() + 1e-12)
            )
        except Exception:
            feat["zig_subbin_energy_ratio"] = 0.0

        # SUB-BIN around local window (fine local features)
        try:
            top_idx = int(np.argmax(mean_psd))
            lo = max(0, top_idx - 4)
            hi = min(NFFT - 1, top_idx + 4)
            local_db = mean_psd_db[lo : hi + 1]
            frac_peak_local, peak_est_local_db = parabolic_peak_interpolation(local_db)
            feat["subbin_frac_local_global"] = float(lo + frac_peak_local)
            feat["subbin_peak_db_local"] = float(peak_est_local_db)
            feat["subbin_bw_bins_local"] = float(
                bw_estimate_from_psd(local_db, bin_hz=1.0, thr_db_offset=-3.0)
            )
        except Exception:
            feat["subbin_frac_local_global"] = float(np.argmax(mean_psd))
            feat["subbin_peak_db_local"] = 0.0
            feat["subbin_bw_bins_local"] = 0.0

        # convert sub-bin fractional indices to Hz
        if freqs is not None:
            try:
                frac = feat["subbin_frac_local_global"]
                idx_floor = int(np.floor(frac))
                idx_ceil = min(idx_floor + 1, NFFT - 1)
                fracpart = frac - idx_floor
                feat["subbin_peak_hz"] = float(
                    freqs[idx_floor] + fracpart * (freqs[idx_ceil] - freqs[idx_floor])
                )
            except Exception:
                feat["subbin_peak_hz"] = float(0.0)
        else:
            # approximate mapping using nominal FC + span
            try:
                frac = feat["subbin_frac_local_global"]
                bin_width_hz = ASSUMED_SPAN_HZ / float(NFFT)
                f0 = FC_CENTER_HZ - (ASSUMED_SPAN_HZ / 2.0)
                feat["subbin_peak_hz"] = float(f0 + frac * bin_width_hz)
            except Exception:
                feat["subbin_peak_hz"] = float(0.0)

        # --- init CF/BW placeholders (may be overwritten by CSV / estimates) ---
        feat["Zigbee_CF"] = None
        feat["Zigbee_BW"] = None
        feat["BLE_CF"] = None
        feat["BLE_BW"] = None
        feat["Mic_CF"] = None
        feat["Mic_BW"] = None

        # labels + TRUE BW from CSV (CF will come from sub-bin estimator)
        try:
            feat["Zigbee_Flag"] = int(df.iloc[0, COL_ZIG])
            feat["BLE_Flag"] = int(df.iloc[0, COL_BLE])
            feat["Microwave_Flag"] = int(df.iloc[0, COL_MIC])
            feat["InterferenceType"] = (
                str(df.iloc[0, COL_TYPE]) if df.shape[1] > COL_TYPE else "NA"
            )
            feat["ZigbeeDuty"] = float(df.iloc[0, COL_ZDUTY])
            feat["BLEDuty"] = float(df.iloc[0, COL_BDUTY])
            feat["MicDuty"] = float(df.iloc[0, COL_MDUTY])

            # IMPORTANT: only BW from CSV; CF is NOT read here
            if df.shape[1] > COL_MIC_BW:
                feat["Zigbee_BW"] = float(df.iloc[0, COL_ZIG_BW])
                feat["BLE_BW"]    = float(df.iloc[0, COL_BLE_BW])
                feat["Mic_BW"]    = float(df.iloc[0, COL_MIC_BW])
        except Exception as e:
            skipped.append((fname, f"label_parse_err:{e}"))
            continue

        # If CF not provided in CSV, estimate using sub-bin peak + local BW
        try:
            if feat.get("Zigbee_CF") is None:
                frac = feat.get(
                    "subbin_frac_local_global", float(np.argmax(mean_psd))
                )

                if freqs is not None:
                    idx_floor = int(np.floor(frac))
                    idx_ceil = min(idx_floor + 1, NFFT - 1)
                    fracpart = frac - idx_floor
                    est_cf = float(
                        freqs[idx_floor]
                        + fracpart * (freqs[idx_ceil] - freqs[idx_floor])
                    )
                    est_bw_hz = float(feat.get("subbin_bw_bins_local", 0.0)) * bin_hz
                else:
                    bin_width_hz = ASSUMED_SPAN_HZ / float(NFFT)
                    f0 = FC_CENTER_HZ - (ASSUMED_SPAN_HZ / 2.0)
                    est_cf = float(f0 + frac * bin_width_hz)
                    est_bw_hz = float(feat.get("subbin_bw_bins_local", 0.0)) * bin_width_hz

                # set CF from estimate (same for all three for now)
                feat["Zigbee_CF"] = float(est_cf)
                feat["BLE_CF"]    = float(est_cf)
                feat["Mic_CF"]    = float(est_cf)

                # only fill BW if it wasn't already read from CSV
                if feat.get("Zigbee_BW") is None:
                    feat["Zigbee_BW"] = float(max(1.0, est_bw_hz))
                if feat.get("BLE_BW") is None:
                    feat["BLE_BW"]    = float(max(1.0, est_bw_hz))
                if feat.get("Mic_BW") is None:
                    feat["Mic_BW"]    = float(max(1.0, est_bw_hz))
        except Exception:
            feat["Zigbee_CF"] = 0.0
            feat["BLE_CF"]    = 0.0
            feat["Mic_CF"]    = 0.0
            if feat.get("Zigbee_BW") is None:
                feat["Zigbee_BW"] = 0.0
            if feat.get("BLE_BW") is None:
                feat["BLE_BW"] = 0.0
            if feat.get("Mic_BW") is None:
                feat["Mic_BW"] = 0.0

        sessions.append(feat)

    master_df = pd.DataFrame(sessions).reset_index(drop=True)
    master_df.replace([np.inf, -np.inf], np.nan, inplace=True)
    before = len(master_df)
    master_df.dropna(inplace=True)

    print(
        f"Loaded sessions: {len(master_df)}   Skipped files: {len(skipped)} (showing up to 10):"
    )
    for s in skipped[:10]:
        print(" ", s)
    if len(master_df) != before:
        print(
            f"Dropped {before - len(master_df)} sessions due to NaNs/inf after feature extraction."
        )
    return master_df

# ---------- oversampling helper ----------
def oversample_minority_simple(X, y, target_min=TARGET_MIN_SAMPLES, random_state=RANDOM_STATE):
    pos_idx = np.where(y == 1)[0]
    n_pos = len(pos_idx)
    if n_pos >= target_min or n_pos == 0:
        return X, y
    need = target_min - n_pos
    rng = np.random.RandomState(random_state)
    pick = rng.choice(pos_idx, size=need, replace=True)
    X_aug = np.vstack([X, X[pick]])
    y_aug = np.hstack([y, y[pick]])
    return X_aug, y_aug

# ---------- classifier helpers ----------
def train_calibrated_ensemble_classifier(X_tr, y_tr, X_val, y_val, quick_search=False):
    if quick_search:
        param_dist_rf = {
            "n_estimators": [300, 600, 800],
            "max_depth": [None, 12, 18],
            "min_samples_leaf": [1, 2, 3],
        }
        rf_search = RandomizedSearchCV(
            RandomForestClassifier(
                class_weight="balanced_subsample", n_jobs=-1, random_state=RANDOM_STATE
            ),
            param_dist_rf,
            n_iter=min(12, RANDOM_SEARCH_ITERS),
            scoring="f1",
            cv=3,
            random_state=RANDOM_STATE,
        )
        rf_search.fit(X_tr, y_tr)
        best_rf = rf_search.best_estimator_
    else:
        best_rf = RandomForestClassifier(
            n_estimators=1200,
            max_depth=None,
            min_samples_leaf=1,
            class_weight="balanced_subsample",
            n_jobs=-1,
            random_state=RANDOM_STATE,
        )

    hgb = HistGradientBoostingClassifier(
        max_iter=600,
        learning_rate=0.06,
        max_depth=12,
        early_stopping=True,
        random_state=RANDOM_STATE,
    )

    # calibrate both if possible
    try:
        cal_rf = CalibratedClassifierCV(best_rf, cv=3, method="sigmoid")
        cal_rf.fit(X_tr, y_tr)
    except Exception:
        best_rf.fit(X_tr, y_tr)
        cal_rf = best_rf

    try:
        cal_hgb = CalibratedClassifierCV(hgb, cv=3, method="sigmoid")
        cal_hgb.fit(X_tr, y_tr)
    except Exception:
        hgb.fit(X_tr, y_tr)
        cal_hgb = hgb

    p_rf = (
        cal_rf.predict_proba(X_val)[:, 1]
        if hasattr(cal_rf, "predict_proba")
        else cal_rf.predict(X_val).astype(float)
    )
    p_hgb = (
        cal_hgb.predict_proba(X_val)[:, 1]
        if hasattr(cal_hgb, "predict_proba")
        else cal_hgb.predict(X_val).astype(float)
    )
    p_avg = 0.5 * (p_rf + p_hgb)

    models = {"rf": cal_rf, "hgb": cal_hgb}
    return models, p_avg

def sweep_thresholds(probs, y_true, thresholds=None):
    if thresholds is None:
        thresholds = np.linspace(0.02, 0.98, 97)
    f1s = []
    for t in thresholds:
        preds = (probs >= t).astype(int)
        f1s.append(f1_score(y_true, preds, zero_division=0))
    f1s = np.array(f1s)
    best_idx = int(np.nanargmax(f1s))
    return float(thresholds[best_idx]), float(f1s[best_idx]), f1s, thresholds

# ---------- regressor helpers ----------
def train_regressor_ensemble(X_tr, y_tr, X_val, y_val, quick_search=False):
    if quick_search:
        param_dist_rf = {
            "n_estimators": [200, 300, 400],
            "max_depth": [None, 12, 18],
            "min_samples_leaf": [1, 2, 3],
        }
        rf_search = RandomizedSearchCV(
            RandomForestRegressor(n_jobs=1, random_state=RANDOM_STATE),
            param_dist_rf,
            n_iter=12,
            cv=3,
            scoring="neg_mean_absolute_error",
            random_state=RANDOM_STATE,
        )
        rf_search.fit(X_tr, y_tr)
        rf = rf_search.best_estimator_
    else:
        rf = RandomForestRegressor(
            n_estimators=800,
            max_depth=None,
            min_samples_leaf=2,
            n_jobs=1,
            random_state=RANDOM_STATE,
        )

    try:
        hgb = HistGradientBoostingRegressor(
            max_iter=800,
            learning_rate=0.05,
            max_depth=12,
            early_stopping=True,
            random_state=RANDOM_STATE,
        )
        hgb.fit(X_tr, y_tr)
    except Exception:
        hgb = HistGradientBoostingRegressor(
            max_iter=400, learning_rate=0.06, max_depth=10, random_state=RANDOM_STATE
        )
        hgb.fit(X_tr, y_tr)

    rf.fit(X_tr, y_tr)
    return {"rf": rf, "hgb": hgb}, None

# ---------- CF/BW single regressor trainer ----------
def train_single_cf_bw_regressor(X, y, random_state=RANDOM_STATE, max_features=140):
    """
    Generic trainer used for both CF and BW targets.
    Splits into train/val/test, scales, selects top features, trains RF + HGB,
    and returns dict containing scaler, selector, models, and metrics.
    """
    X_temp, X_test, y_temp, y_test = train_test_split(
        X, y, test_size=0.20, random_state=random_state
    )
    X_tr, X_val, y_tr, y_val = train_test_split(
        X_temp, y_temp, test_size=0.25, random_state=random_state
    )  # 60/20/20

    scaler = StandardScaler()
    X_tr_s = scaler.fit_transform(X_tr)
    X_val_s = scaler.transform(X_val)
    X_test_s = scaler.transform(X_test)

    sel_base = RandomForestRegressor(n_estimators=300, n_jobs=-1, random_state=random_state)
    sel_base.fit(X_tr_s, y_tr)
    selector = SelectFromModel(
        sel_base,
        prefit=True,
        threshold=-np.inf,
        max_features=min(max_features, X_tr_s.shape[1]),
    )
    X_tr_sel = selector.transform(X_tr_s)
    X_val_sel = selector.transform(X_val_s)
    X_test_sel = selector.transform(X_test_s)

    rf = RandomForestRegressor(n_estimators=600, n_jobs=-1, random_state=random_state)
    rf.fit(X_tr_sel, y_tr)

    try:
        hgb = HistGradientBoostingRegressor(
            max_iter=600,
            learning_rate=0.06,
            max_depth=12,
            early_stopping=True,
            random_state=random_state,
        )
        hgb.fit(X_tr_sel, y_tr)
    except Exception:
        hgb = HistGradientBoostingRegressor(
            max_iter=300, learning_rate=0.08, max_depth=10, random_state=random_state
        )
        hgb.fit(X_tr_sel, y_tr)

    pred_val = 0.6 * hgb.predict(X_val_sel) + 0.4 * rf.predict(X_val_sel)
    pred_test = 0.6 * hgb.predict(X_test_sel) + 0.4 * rf.predict(X_test_sel)

    mae_val = mean_absolute_error(y_val, pred_val)
    rmse_val = math.sqrt(mean_squared_error(y_val, pred_val))
    r2_val = r2_score(y_val, pred_val)

    mae_test = mean_absolute_error(y_test, pred_test)
    rmse_test = math.sqrt(mean_squared_error(y_test, pred_test))
    r2_test = r2_score(y_test, pred_test)

    models = {"rf": rf, "hgb": hgb}
    results = {
        "scaler": scaler,
        "selector": selector,
        "models": models,
        "val_metrics": {"mae": mae_val, "rmse": rmse_val, "r2": r2_val},
        "test_metrics": {"mae": mae_test, "rmse": rmse_test, "r2": r2_test},
    }
    return results

# ---------- MAIN train & evaluate ----------
def train_and_evaluate(master_df):
    # feature sets
    exclude = [
        "Zigbee_Flag",
        "BLE_Flag",
        "Microwave_Flag",
        "InterferenceType",
        "ZigbeeDuty",
        "BLEDuty",
        "MicDuty",
        "Zigbee_CF",
        "Zigbee_BW",
        "BLE_CF",
        "BLE_BW",
        "Mic_CF",
        "Mic_BW",
    ]
    all_feature_cols = [c for c in master_df.columns if c not in exclude]

    core_feature_cols = [
        c
        for c in all_feature_cols
        if not c.startswith("zig_")
        and not c.startswith("subbin_")
        and not c.startswith("peak_")
        and not c.startswith("centroid_")
    ]
    expanded_feature_cols = core_feature_cols + [
        c
        for c in all_feature_cols
        if (
            c.startswith("zig_")
            or c.startswith("subbin_")
            or "subbin" in c
            or "peak" in c
            or "centroid" in c
            or "top" in c
        )
    ]

    print(
        f"Feature counts -> core: {len(core_feature_cols)}  expanded: {len(expanded_feature_cols)}"
    )

    X_core = master_df[core_feature_cols].values
    X_expanded = master_df[expanded_feature_cols].values

    Y_cls = (
        master_df[["Zigbee_Flag", "BLE_Flag", "Microwave_Flag"]]
        .values.astype(int)
    )
    Y_reg = (
        master_df[["ZigbeeDuty", "BLEDuty", "MicDuty"]]
        .values.astype(float)
    )
    cls_labels = ["Zigbee_Flag", "BLE_Flag", "Microwave_Flag"]

    # stratified split by combination of 3 flags
    combos = ["".join(map(str, row)) for row in Y_cls]
    indices = np.arange(len(master_df))

    idx_temp, idx_test = train_test_split(
        indices, test_size=0.20, random_state=RANDOM_STATE, stratify=combos
    )
    combos_temp = [combos[i] for i in idx_temp]
    idx_tr, idx_val = train_test_split(
        idx_temp, test_size=0.25, random_state=RANDOM_STATE, stratify=combos_temp
    )

    Xexp_tr = X_expanded[idx_tr]
    Xexp_val = X_expanded[idx_val]
    Xexp_test = X_expanded[idx_test]
    Xcore_tr = X_core[idx_tr]
    Xcore_val = X_core[idx_val]
    Xcore_test = X_core[idx_test]

    Y_tr_cls = Y_cls[idx_tr]
    Y_val_cls = Y_cls[idx_val]
    Y_test_cls = Y_cls[idx_test]
    Y_tr_reg = Y_reg[idx_tr]
    Y_val_reg = Y_reg[idx_val]
    Y_test_reg = Y_reg[idx_test]

    print(
        "Split sizes -> Train (expanded):",
        Xexp_tr.shape,
        "Val:",
        Xexp_val.shape,
        "Test:",
        Xexp_test.shape,
    )
    print(
        "Split sizes -> Train (core):",
        Xcore_tr.shape,
        "Val:",
        Xcore_val.shape,
        "Test:",
        Xcore_test.shape,
    )

    # global scalers (mostly for diagnostics; per-label scalers used later)
    scaler_core_global = StandardScaler()
    Xcore_tr_s = scaler_core_global.fit_transform(Xcore_tr)
    Xcore_val_s = scaler_core_global.transform(Xcore_val)
    Xcore_test_s = scaler_core_global.transform(Xcore_test)

    scaler_exp_global = StandardScaler()
    Xexp_tr_s = scaler_exp_global.fit_transform(Xexp_tr)
    Xexp_val_s = scaler_exp_global.transform(Xexp_val)
    Xexp_test_s = scaler_exp_global.transform(Xexp_test)

    # --- per-label feature selectors (no union) ---
    per_label_features = {}
    per_label_masks = {}
    per_label_scalers = {}
    for i, label in enumerate(cls_labels):
        sel_rf = RandomForestClassifier(
            n_estimators=400, n_jobs=-1, random_state=RANDOM_STATE
        )
        sel_rf.fit(Xexp_tr_s, Y_tr_cls[:, i])
        sel_i = SelectFromModel(
            sel_rf,
            prefit=True,
            threshold=-np.inf,
            max_features=300,
        )
        mask_i = sel_i.get_support()
        feats_i = np.array(expanded_feature_cols)[mask_i].tolist()
        per_label_features[label] = feats_i
        per_label_masks[label] = mask_i
        print(f"[Selector] {label} -> kept {len(feats_i)} features")

    # ---------- CLASSIFICATION ----------
    cls_models = {}
    val_probas = {}
    best_thresholds = {}
    preds_test_labels = {}

    for i, label in enumerate(cls_labels):
        print(f"\nTraining classification ensemble for {label} ...")
        mask = per_label_masks[label]
        scaler_label = StandardScaler()
        X_tr_label = Xexp_tr[:, mask]
        X_val_label = Xexp_val[:, mask]
        X_test_label = Xexp_test[:, mask]
        X_tr_label_s = scaler_label.fit_transform(X_tr_label)
        X_val_label_s = scaler_label.transform(X_val_label)
        X_test_label_s = scaler_label.transform(X_test_label)
        per_label_scalers[label] = scaler_label

        X_train_i = X_tr_label_s.copy()
        y_train_i = Y_tr_cls[:, i].copy()

        rng = np.random.RandomState(RANDOM_STATE)
        if OVERSAMPLE_MINORITY and np.sum(y_train_i) > 0:
            if label == "Zigbee_Flag":
                pos_idx = np.where(y_train_i == 1)[0]
                n_pos = len(pos_idx)
                synth_n = min(1500, max(400, 3 * n_pos))
                if n_pos > 0:
                    picks = rng.choice(pos_idx, size=synth_n, replace=True)
                    synth_X = X_train_i[picks].copy()
                    # jitter Zigbee-ish features slightly
                    for fi, fname in enumerate(
                        np.array(per_label_features[label])
                    ):
                        if any(
                            key in fname
                            for key in [
                                "zig_",
                                "subbin",
                                "peak",
                                "top1",
                                "centroid",
                            ]
                        ):
                            synth_X[:, fi] *= (1.0 + 0.02 * rng.randn(synth_n))
                    X_train_i = np.vstack([X_train_i, synth_X])
                    y_train_i = np.hstack(
                        [y_train_i, np.ones(synth_n, dtype=int)]
                    )
                X_train_i, y_train_i = oversample_minority_simple(
                    X_train_i, y_train_i, target_min=1500
                )
            else:
                X_train_i, y_train_i = oversample_minority_simple(
                    X_train_i, y_train_i, target_min=TARGET_MIN_SAMPLES
                )

        models_i, valp = train_calibrated_ensemble_classifier(
            X_train_i, y_train_i, X_val_label_s, Y_val_cls[:, i], quick_search=QUICK_SEARCH
        )
        cls_models[label] = models_i
        val_probas[label] = valp
        t_best, f1_best, f1s, threshs = sweep_thresholds(
            valp, Y_val_cls[:, i]
        )
        best_thresholds[label] = {
            "threshold": t_best,
            "f1_val": f1_best,
            "thresholds": threshs.tolist(),
            "f1s": f1s.tolist(),
        }
        print(
            f"Label {label}: best threshold {t_best:.3f} => F1 (val) {f1_best:.4f}"
        )

        mdl_rf = models_i["rf"]
        mdl_hgb = models_i["hgb"]
        p_rf_test = (
            mdl_rf.predict_proba(X_test_label_s)[:, 1]
            if hasattr(mdl_rf, "predict_proba")
            else mdl_rf.predict(X_test_label_s).astype(float)
        )
        p_hgb_test = (
            mdl_hgb.predict_proba(X_test_label_s)[:, 1]
            if hasattr(mdl_hgb, "predict_proba")
            else mdl_hgb.predict(X_test_label_s).astype(float)
        )
        proba_test_avg = 0.5 * (p_rf_test + p_hgb_test)
        preds_test_labels[label] = (
            proba_test_avg >= best_thresholds[label]["threshold"]
        ).astype(int)

    preds_test = np.vstack(
        [
            preds_test_labels["Zigbee_Flag"],
            preds_test_labels["BLE_Flag"],
            preds_test_labels["Microwave_Flag"],
        ]
    ).T

    exact_match = (preds_test == Y_test_cls).all(axis=1).mean()
    ham = hamming_loss(Y_test_cls, preds_test)
    print("\n=== Classification Test evaluation ===")
    print("Exact-match (all 3 correct):", exact_match)
    print("Hamming loss:", ham)
    for i, label in enumerate(cls_labels):
        print(f"\nLabel: {label}")
        print(
            classification_report(
                Y_test_cls[:, i], preds_test[:, i], digits=4, zero_division=0
            )
        )
        cm = confusion_matrix(Y_test_cls[:, i], preds_test[:, i])
        print(f"{label} confusion:\n{cm}")

    df_pred = master_df.iloc[idx_test].copy().reset_index(drop=True)
    df_pred["pred_Zigbee"] = preds_test[:, 0]
    df_pred["pred_BLE"] = preds_test[:, 1]
    df_pred["pred_Mic"] = preds_test[:, 2]
    df_pred.to_csv(
        os.path.join(MODEL_OUT_DIR, "per_sample_class_predictions.csv"),
        index=False,
    )
    print(
        "Saved per-sample predictions to:",
        os.path.join(MODEL_OUT_DIR, "per_sample_class_predictions.csv"),
    )

    # ---------- DUTY regressors (conditional on flag=1) ----------
    reg_models = {}
    reg_test_preds = {}
    reg_metrics = {}
    reg_targets = ["ZigbeeDuty", "BLEDuty", "MicDuty"]

    if REGRESSOR_ENS:
        for j, target_col in enumerate(reg_targets):
            print(f"\nTraining Conditional Regressors for {target_col} ...")
            flag_idx = j
            present_tr_indices = np.where(Y_tr_cls[:, flag_idx] == 1)[0]
            if len(present_tr_indices) == 0:
                print("  No positive samples in train; skipping.")
                reg_models[target_col] = None
                continue

            if target_col == "ZigbeeDuty":
                feats_for_zig = per_label_features["Zigbee_Flag"]
                sel_mask_zig = [c in feats_for_zig for c in expanded_feature_cols]
                X_tr_reg_present = Xexp_tr[present_tr_indices][:, sel_mask_zig]
                X_val_reg = Xexp_val[:, sel_mask_zig]
                X_test_reg = Xexp_test[:, sel_mask_zig]
            else:
                X_tr_reg_present = Xcore_tr[present_tr_indices]
                X_val_reg = Xcore_val
                X_test_reg = Xcore_test

            Y_tr_reg_present = Y_tr_reg[present_tr_indices, j]
            print(f"   Training samples used: {len(Y_tr_reg_present)} (where flag=1)")

            if len(Y_tr_reg_present) < 40:
                print(
                    f"   Warning: Insufficient positive samples for {target_col}. Skipping regressor training."
                )
                reg_models[target_col] = None
                continue

            if target_col == "ZigbeeDuty":
                rng = np.random.RandomState(RANDOM_STATE)
                n_pos = len(Y_tr_reg_present)
                n_synth = min(800, max(200, n_pos))
                picks = rng.choice(np.arange(n_pos), size=n_synth, replace=True)
                synth_X = X_tr_reg_present[picks].copy()
                for fi in range(synth_X.shape[1]):
                    synth_X[:, fi] *= (1.0 + 0.015 * rng.randn(n_synth))
                synth_y = Y_tr_reg_present[picks] + 0.4 * rng.randn(n_synth)
                X_tr_reg_present = np.vstack([X_tr_reg_present, synth_X])
                Y_tr_reg_present = np.hstack([Y_tr_reg_present, synth_y])

            scaler_reg = StandardScaler()
            X_tr_s = scaler_reg.fit_transform(X_tr_reg_present)
            X_val_s = scaler_reg.transform(X_val_reg)
            X_test_s = scaler_reg.transform(X_test_reg)

            sel_base = RandomForestRegressor(
                n_estimators=400, n_jobs=-1, random_state=RANDOM_STATE
            )
            sel_base.fit(X_tr_s, Y_tr_reg_present)
            selector = SelectFromModel(
                sel_base,
                prefit=True,
                threshold=-np.inf,
                max_features=220,
            )
            X_tr_sel = selector.transform(X_tr_s)
            X_val_sel = selector.transform(X_val_s)
            X_test_sel = selector.transform(X_test_s)

            models_r, _ = train_regressor_ensemble(
                X_tr_sel,
                Y_tr_reg_present,
                X_val_sel,
                Y_val_reg[:, j],
                quick_search=QUICK_SEARCH,
            )
            reg_models[target_col] = {
                "models": models_r,
                "scaler": scaler_reg,
                "selector": selector,
            }

            cls_label = cls_labels[j]
            val_cls_preds = (
                val_probas[cls_label]
                >= best_thresholds[cls_label]["threshold"]
            ).astype(int)
            full_val_preds_rf = models_r["rf"].predict(X_val_sel)
            full_val_preds_hgb = models_r["hgb"].predict(X_val_sel)
            gated_valpreds = np.zeros_like(Y_val_reg[:, j])
            gated_valpreds[val_cls_preds == 1] = 0.5 * (
                full_val_preds_rf[val_cls_preds == 1]
                + full_val_preds_hgb[val_cls_preds == 1]
            )
            mae_val = mean_absolute_error(Y_val_reg[:, j], gated_valpreds)
            rmse_val = math.sqrt(
                mean_squared_error(Y_val_reg[:, j], gated_valpreds)
            )
            r2_val = r2_score(Y_val_reg[:, j], gated_valpreds)
            print(
                f"Validation regression (MAE RMSE R2): {mae_val:.3f} {rmse_val:.3f} {r2_val:.3f}"
            )

            test_cls_preds = preds_test[:, j]
            p_rf_test = models_r["rf"].predict(X_test_sel)
            p_hgb_test = models_r["hgb"].predict(X_test_sel)
            gated_test_avg = np.zeros_like(Y_test_reg[:, j])
            gated_test_avg[test_cls_preds == 1] = 0.5 * (
                p_rf_test[test_cls_preds == 1]
                + p_hgb_test[test_cls_preds == 1]
            )
            reg_test_preds[target_col] = gated_test_avg

            mae_test = mean_absolute_error(Y_test_reg[:, j], gated_test_avg)
            rmse_test = math.sqrt(
                mean_squared_error(Y_test_reg[:, j], gated_test_avg)
            )
            r2_test = r2_score(Y_test_reg[:, j], gated_test_avg)
            reg_metrics[target_col] = {
                "mae": mae_test,
                "rmse": rmse_test,
                "r2": r2_test,
            }
            print(
                f"Test regression (MAE RMSE R2) for {target_col}: {mae_test:.3f} {rmse_test:.3f} {r2_test:.3f}"
            )

    # ---------- CF regressors ONLY (per-target, using ESTIMATED CF) ----------
    cf_bw_artifacts = {}
    has_cf = all(c in master_df.columns for c in ["Zigbee_CF", "BLE_CF", "Mic_CF"])
    if has_cf:
        print("\nTraining CF regressors (per-target, est CF)...")
        exclude_cols_cf = [
            "Zigbee_Flag",
            "BLE_Flag",
            "Microwave_Flag",
            "ZigbeeDuty",
            "BLEDuty",
            "MicDuty",
            "Zigbee_CF",
            "Zigbee_BW",
            "BLE_CF",
            "BLE_BW",
            "Mic_CF",
            "Mic_BW",
            "InterferenceType",
        ]
        feature_cols_cf = [c for c in master_df.columns if c not in exclude_cols_cf]
        X_all_cf = master_df[feature_cols_cf].values
        targets_cf = {
            "Zigbee_CF": ("Zigbee_CF", 0),
            "BLE_CF": ("BLE_CF", 1),
            "Mic_CF": ("Mic_CF", 2),
        }
        flags_mat = master_df[["Zigbee_Flag", "BLE_Flag", "Microwave_Flag"]].values
        for tgt_name, (tcol, flag_idx) in targets_cf.items():
            present_mask = flags_mat[:, flag_idx] == 1
            n_present = int(present_mask.sum())
            print(f"Target {tgt_name}: samples present = {n_present}")
            if n_present < 30:
                print("  insufficient samples, skipping")
                continue
            y = master_df.loc[present_mask, tcol].values.astype(float)
            X = X_all_cf[present_mask]
            res = train_single_cf_bw_regressor(
                X, y, random_state=RANDOM_STATE, max_features=140
            )
            fname = f"{tgt_name}_regressor_subbin.joblib"
            joblib.dump(res, os.path.join(CFBW_OUT_DIR, fname))
            cf_bw_artifacts[tgt_name] = {
                "artifact": fname,
                "test_metrics": res["test_metrics"],
                "val_metrics": res["val_metrics"],
            }
            print(
                f"  Saved CF artifact: {fname}; test_metrics: {res['test_metrics']}"
            )
    else:
        print("CF columns not found in master_df; skipping CF regressors.")

    # ---------- BW regressors (per-target, TRUE BW where available) ----------
    bw_artifacts = {}
    has_bw = all(c in master_df.columns for c in ["Zigbee_BW", "BLE_BW", "Mic_BW"])
    if has_bw:
        print("\nTraining BW regressors (per-target, sub-bin features)...")
        exclude_cols_bw = [
            "Zigbee_Flag",
            "BLE_Flag",
            "Microwave_Flag",
            "ZigbeeDuty",
            "BLEDuty",
            "MicDuty",
            "Zigbee_CF",
            "Zigbee_BW",
            "BLE_CF",
            "BLE_BW",
            "Mic_CF",
            "Mic_BW",
            "InterferenceType",
        ]
        feature_cols_bw = [c for c in master_df.columns if c not in exclude_cols_bw]
        X_all_bw = master_df[feature_cols_bw].values

        targets_bw = {
            "Zigbee_BW": ("Zigbee_BW", 0),
            "BLE_BW": ("BLE_BW", 1),
            "Mic_BW": ("Mic_BW", 2),
        }
        flags_mat = master_df[["Zigbee_Flag", "BLE_Flag", "Microwave_Flag"]].values

        for tgt_name, (tcol, flag_idx) in targets_bw.items():
            present_mask = flags_mat[:, flag_idx] == 1
            n_present = int(present_mask.sum())
            print(f"Target {tgt_name}: samples present = {n_present}")
            if n_present < 30:
                print("  insufficient samples, skipping.")
                continue

            y = master_df.loc[present_mask, tcol].values.astype(float)
            X = X_all_bw[present_mask]

            res = train_single_cf_bw_regressor(
                X, y, random_state=RANDOM_STATE, max_features=140
            )

            fname = f"{tgt_name}_bw_regressor_subbin.joblib"
            joblib.dump(res, os.path.join(CFBW_OUT_DIR, fname))
            bw_artifacts[tgt_name] = {
                "artifact": fname,
                "val_metrics": res["val_metrics"],
                "test_metrics": res["test_metrics"],
            }
            print(
                f"  Saved BW artifact: {fname}; test_metrics: {res['test_metrics']}"
            )
    else:
        print("BW columns not found in master_df; skipping BW regressors.")

    # ---------- Save pipeline artifacts ----------
    meta = {
        "core_feature_cols": core_feature_cols,
        "expanded_feature_cols": expanded_feature_cols,
        "per_label_features": per_label_features,
        "classification_thresholds": {
            k: v["threshold"] for k, v in best_thresholds.items()
        },
        "random_state": RANDOM_STATE,
    }
    save_obj = {
        "cls_models": cls_models,
        "reg_models": reg_models,
        "per_label_masks": per_label_masks,
        "per_label_scalers": per_label_scalers,
        "meta": meta,
    }
    joblib.dump(save_obj, os.path.join(MODEL_OUT_DIR, "pipeline_artifacts_all.joblib"))
    with open(os.path.join(MODEL_OUT_DIR, "pipeline_meta.json"), "w") as fh:
        json.dump(meta, fh, indent=2)

    if REGRESSOR_ENS:
        df_reg_test = pd.DataFrame(
            {
                "true_ZigbeeDuty": Y_test_reg[:, 0],
                "pred_ZigbeeDuty": reg_test_preds.get(
                    "ZigbeeDuty", np.full_like(Y_test_reg[:, 0], np.nan)
                ),
                "true_BLEDuty": Y_test_reg[:, 1],
                "pred_BLEDuty": reg_test_preds.get(
                    "BLEDuty", np.full_like(Y_test_reg[:, 1], np.nan)
                ),
                "true_MicDuty": Y_test_reg[:, 2],
                "pred_MicDuty": reg_test_preds.get(
                    "MicDuty", np.full_like(Y_test_reg[:, 2], np.nan)
                ),
            }
        )
        df_reg_test.to_csv(
            os.path.join(MODEL_OUT_DIR, "regression_test_predictions_duty.csv"),
            index=False,
        )
        print(
            "Saved regression test predictions (duty) to:",
            os.path.join(MODEL_OUT_DIR, "regression_test_predictions_duty.csv"),
        )

    print("\n=== SUMMARY ===")
    print("Exact-match (class):", exact_match)
    print("Hamming loss:", ham)
    kept_core_len = len(core_feature_cols)
    kept_expanded_len = (
        sum(len(v) for v in per_label_features.values()) // len(per_label_features)
        if len(per_label_features) > 0
        else len(expanded_feature_cols)
    )
    print("Kept core features:", kept_core_len)
    print("Kept expanded features (avg per-label):", kept_expanded_len)
    if REGRESSOR_ENS:
        print("Regression metrics (test, DUTY):")
        for k, v in reg_metrics.items():
            print(
                f" {k} -> MAE={v['mae']:.3f}, RMSE={v['rmse']:.3f}, R2={v['r2']:.3f}"
            )

    return {
        "cls_models": cls_models,
        "best_thresholds": best_thresholds,
        "reg_models": reg_models,
        "cf_bw_artifacts": cf_bw_artifacts,
        "bw_artifacts": bw_artifacts,
        "meta": meta,
    }

# ------------- MAIN -------------
if __name__ == "__main__":
    print("Building master dataframe with enhanced features + sub-bin...")
    master = build_master_df()
    print("Master df shape:", master.shape)
    if len(master) < 30:
        raise SystemExit("Not enough valid sessions to train.")
    results = train_and_evaluate(master)
    print("\nAll done. Artifacts saved to:", MODEL_OUT_DIR)