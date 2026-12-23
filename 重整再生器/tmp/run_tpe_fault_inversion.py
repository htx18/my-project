# run_tpe_fault_inversion.py
# Closed-loop TPE Bayesian Fault Inversion using Optuna + Persistent COMSOL-MATLAB Worker.
# Ground Truth: Case 6 (beta_clog=0.92, z_clog=2.60m, L_clog=1.30m, alpha_skew=+0.45)
# Observations: 6 axial bed thermocouples + 3 axial outer-wall pressure taps (9 virtual DCS sensors).

import os
import sys
import time
import json
import shutil
import subprocess
import numpy as np
import pandas as pd
import scipy.io as sio
from scipy.interpolate import LinearNDInterpolator
import optuna
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

WORK_DIR = r'D:\资料-重整\学习资料\重整再生器\tmp'
ARTIFACT_DIR = r'C:\Users\htx20\.gemini\antigravity\brain\4fc516c1-e461-489e-8e3f-740ce17bbf73'
os.chdir(WORK_DIR)

REQ_FILE   = os.path.join(WORK_DIR, 'tpe_request.json')
REQ_TMP    = os.path.join(WORK_DIR, 'tpe_request.tmp')
RESP_FILE  = os.path.join(WORK_DIR, 'tpe_response.json')
READY_FILE = os.path.join(WORK_DIR, 'tpe_worker_ready.flag')
CSV_FILE   = os.path.join(WORK_DIR, 'tpe_fault_inversion_45trials.csv')

# Ground Truth Fault Parameters (Case 6)
TRUE_PARAMS = {
    'beta_clog':  0.92,
    'z_clog':     2.60,
    'L_clog':     1.30,
    'alpha_skew': 0.45,
}

# Virtual DCS Sensor Coordinates (identical to comsol_tpe_worker.m)
H_BED, R_OUT, R_IN_BOT, R_IN_TOP = 4.84, 1.25, 0.75, 1.00
Z_T = np.array([0.6, 1.4, 2.2, 3.0, 3.8, 4.4])
R_IN_T = R_IN_BOT + (R_IN_TOP - R_IN_BOT) * (Z_T / H_BED)
R_T = R_IN_T + 0.5 * (R_OUT - R_IN_T)

Z_P = np.array([0.8, 2.4, 4.0])
R_P = np.array([1.24, 1.24, 1.24])


def load_ground_truth_observations():
    mat = sio.loadmat(os.path.join(WORK_DIR, 'my_cone_fault_sparse.mat'))['res']
    r  = mat['r'][0, 0].ravel()
    z  = mat['z'][0, 0].ravel()
    Ts = mat['Ts_C'][0, 0].ravel()
    p  = mat['p_Pa'][0, 0].ravel()

    fT = LinearNDInterpolator(np.c_[r, z], Ts)
    fP = LinearNDInterpolator(np.c_[r, z], p)
    T_true = fT(R_T, Z_T)
    P_true = fP(R_P, Z_P)
    dp_true = float(np.max(p) - np.min(p))
    return T_true, P_true, dp_true, mat


def send_worker_request(payload, timeout=180.0):
    if os.path.exists(RESP_FILE):
        os.remove(RESP_FILE)
    with open(REQ_TMP, 'w', encoding='utf-8') as f:
        json.dump(payload, f)
    os.replace(REQ_TMP, REQ_FILE)

    if payload.get('stop', False):
        return None

    t0 = time.time()
    while not os.path.exists(RESP_FILE):
        if time.time() - t0 > timeout:
            raise TimeoutError(f"Worker timed out after {timeout}s on trial {payload.get('trial_id')}")
        time.sleep(0.1)

    time.sleep(0.05)
    with open(RESP_FILE, 'r', encoding='utf-8') as f:
        resp = json.load(f)
    os.remove(RESP_FILE)
    return resp


def render_report(df, T_true, P_true, best_T, best_P, best_params, gt_mat):
    rec_mat = sio.loadmat(os.path.join(WORK_DIR, 'my_tpe_best_reconstructed.mat'))['res']

    fig = plt.figure(figsize=(20, 11.5), dpi=180, facecolor='white')
    gs = fig.add_gridspec(2, 4, height_ratios=[1.0, 1.15], hspace=0.32, wspace=0.30)
    fig.suptitle('云南单段圆台再生器：基于 Optuna TPE（45 轮）的筛网堵塞 + 催化剂偏流闭环故障反推验证报告',
                 fontsize=15.5, fontweight='bold', y=0.97)

    # Panel A: Convergence Curve
    ax1 = fig.add_subplot(gs[0, 0:2])
    trials = df['trial_id'].values + 1
    losses = df['loss'].values
    best_so_far = np.minimum.accumulate(losses)
    ax1.scatter(trials, losses, c='#4C78A8', alpha=0.65, s=36, label='单次 Trial 综合误差')
    ax1.plot(trials, best_so_far, c='#E45756', lw=2.5, label='历史最优误差曲线')
    ax1.axvline(12.5, color='gray', ls='--', lw=1.2, label='随机探索 -> TPE 贝叶斯引导分界 (n=12)')
    ax1.set_yscale('log')
    ax1.set_xlabel('迭代轮次 (Trial #)', fontsize=10.5)
    ax1.set_ylabel('归一化综合目标误差 Loss (对数尺度)', fontsize=10.5)
    ax1.set_title(f'A. TPE 寻优收敛曲线（最优 Loss = {best_so_far[-1]:.4f}，总耗时 {df["t_solve"].sum()/60:.1f} min）',
                  fontsize=11.5, fontweight='bold')
    ax1.grid(True, which='both', ls=':', alpha=0.5)
    ax1.legend(fontsize=9, loc='upper right')

    # Panel B: Parameter Identification Accuracy
    ax2 = fig.add_subplot(gs[0, 2])
    p_labels = ['堵塞比例\nβ_clog', '堵塞中心\nz_clog (m)', '堵塞长度\nL_clog (m)', '偏流系数\nα_skew']
    p_keys   = ['beta_clog', 'z_clog', 'L_clog', 'alpha_skew']
    true_vals = [TRUE_PARAMS[k] for k in p_keys]
    est_vals  = [best_params[k] for k in p_keys]
    x = np.arange(len(p_keys))
    w = 0.35
    b1 = ax2.bar(x - w/2, true_vals, w, label='真实隐藏故障', color='#2E86AB')
    b2 = ax2.bar(x + w/2, est_vals,  w, label='TPE 反推结果', color='#F18F01')
    for rect, v in zip(b1, true_vals):
        ax2.text(rect.get_x() + rect.get_width()/2, v + 0.06, f'{v:.2f}', ha='center', va='bottom', fontsize=8.5)
    for rect, v in zip(b2, est_vals):
        ax2.text(rect.get_x() + rect.get_width()/2, v + 0.06, f'{v:.2f}', ha='center', va='bottom', fontsize=8.5, fontweight='bold', color='#B35900')
    ax2.set_xticks(x)
    ax2.set_xticklabels(p_labels, fontsize=9)
    ax2.set_ylim(0, max(max(true_vals), max(est_vals)) * 1.22)
    ax2.set_title('B. 四维故障参数反推精度对比', fontsize=11.5, fontweight='bold')
    ax2.legend(fontsize=9)
    ax2.grid(axis='y', ls=':', alpha=0.5)

    # Panel C: Sensor Fit (6 Temperatures + 3 Pressures)
    ax3 = fig.add_subplot(gs[0, 3])
    ax3_r = ax3.twinx()
    l1 = ax3.plot(Z_T, T_true, 'o-', color='#D62728', lw=2, ms=6, label='真实测温 T_s (°C)')
    l2 = ax3.plot(Z_T, best_T, 'x--', color='#FF9896', lw=2, ms=8, mew=2, label='反推测温 T_s (°C)')
    l3 = ax3_r.plot(Z_P, P_true, 's-', color='#1F77B4', lw=2, ms=6, label='真实风压 p (Pa)')
    l4 = ax3_r.plot(Z_P, best_P, '^--', color='#72B7B2', lw=2, ms=7, label='反推风压 p (Pa)')
    ax3.set_xlabel('轴向高度 z (m)', fontsize=10)
    ax3.set_ylabel('床层测温 T_s (°C)', color='#D62728', fontsize=10)
    ax3_r.set_ylabel('外壁表压 p (Pa)', color='#1F77B4', fontsize=10)
    t_rmse = np.sqrt(np.mean((T_true - best_T)**2))
    p_rmse = np.sqrt(np.mean((P_true - best_P)**2))
    ax3.set_title(f'C. 虚拟 DCS 拟合 (T_RMSE={t_rmse:.2f}°C, P_RMSE={p_rmse:.1f}Pa)', fontsize=10.5, fontweight='bold')
    lines = l1 + l2 + l3 + l4
    ax3.legend(lines, [l.get_label() for l in lines], fontsize=8, loc='lower left')
    ax3.grid(True, ls=':', alpha=0.5)

    # Bottom Row: 2D Field Comparison (True vs Reconstructed for p and Ts)
    xi_vec = np.linspace(0, 1, 140)
    z_vec  = np.linspace(0, H_BED, 280)
    XI, Z  = np.meshgrid(xi_vec, z_vec)
    R_in_Z = R_IN_BOT + (R_IN_TOP - R_IN_BOT) * (Z / H_BED)
    R      = R_in_Z + XI * (R_OUT - R_in_Z)
    poly_r = [R_IN_BOT, R_OUT, R_OUT, R_IN_TOP, R_IN_BOT]
    poly_z = [0, 0, H_BED, H_BED, 0]

    panels = [
        (gt_mat,  'p_Pa', 'D1. 真实隐藏故障：压力场 p (Pa)',        TRUE_PARAMS, None),
        (rec_mat, 'p_Pa', 'D2. TPE 反推重构：压力场 p (Pa)',        best_params, None),
        (gt_mat,  'Ts_C', 'D3. 真实隐藏故障：固相温度 T_s (°C)',    TRUE_PARAMS, (440, 515)),
        (rec_mat, 'Ts_C', 'D4. TPE 反推重构：固相温度 T_s (°C)',    best_params, (440, 515)),
    ]

    for idx, (mdata, fld, ptitle, pdict, clim) in enumerate(panels):
        ax = fig.add_subplot(gs[1, idx])
        r_raw = mdata['r'][0, 0].ravel()
        z_raw = mdata['z'][0, 0].ravel()
        v_raw = mdata[fld][0, 0].ravel()
        F = LinearNDInterpolator(np.c_[r_raw, z_raw], v_raw)
        V = F(R, Z)
        vmin = clim[0] if clim else np.nanmin(V)
        vmax = clim[1] if clim else np.nanmax(V)
        pcm = ax.pcolormesh(R, Z, V, shading='auto', cmap='turbo', vmin=vmin, vmax=vmax)
        ax.contour(R, Z, V, levels=8, colors='#222222', linewidths=0.5)
        ax.plot(poly_r, poly_z, 'k-', lw=1.6)
        # Mark clogged screen segment
        z1 = max(0.0, pdict['z_clog'] - pdict['L_clog']/2)
        z2 = min(H_BED, pdict['z_clog'] + pdict['L_clog']/2)
        r1 = R_IN_BOT + (R_IN_TOP - R_IN_BOT) * (z1 / H_BED)
        r2 = R_IN_BOT + (R_IN_TOP - R_IN_BOT) * (z2 / H_BED)
        ax.plot([r1, r2], [z1, z2], 'r-', lw=4.0, label='堵塞段')
        # Mark virtual sensors
        if fld == 'p_Pa':
            ax.scatter(R_P, Z_P, c='white', edgecolors='black', s=45, zorder=5, label='风压测点')
        else:
            ax.scatter(R_T, Z_T, c='white', edgecolors='black', s=45, zorder=5, label='热电偶')
        ax.set_title(ptitle, fontsize=10.5, fontweight='bold')
        ax.set_xlabel('r (m)'); ax.set_ylabel('z (m)')
        ax.set_xlim(0.70, 1.30); ax.set_ylim(-0.1, 5.0)
        fig.colorbar(pcm, ax=ax, fraction=0.046, pad=0.04)
        ax.grid(True, ls=':', alpha=0.4)

    out_png = os.path.join(WORK_DIR, 'my_tpe_inversion_report.png')
    fig.savefig(out_png, bbox_inches='tight', dpi=180)
    plt.close(fig)
    shutil.copy2(out_png, os.path.join(ARTIFACT_DIR, 'my_tpe_inversion_report.png'))
    print(f'[DONE] Saved report figure to {out_png}')


def main():
    print('=== [INIT] Loading Ground Truth Virtual DCS Observations ===')
    T_true, P_true, dp_true, gt_mat = load_ground_truth_observations()
    print(f'True Params: {TRUE_PARAMS}')
    print(f'True T_sensors (°C): {np.round(T_true, 2)}')
    print(f'True P_sensors (Pa): {np.round(P_true, 1)} (DP_max={dp_true:.1f} Pa)')

    if os.path.exists(READY_FILE):
        os.remove(READY_FILE)

    import socket
    def wait_port(port, timeout=30.0):
        t_start = time.time()
        while time.time() - t_start < timeout:
            try:
                with socket.create_connection(('127.0.0.1', port), timeout=1.0):
                    return True
            except OSError:
                time.sleep(0.5)
        return False

    print('=== [LAUNCH] Starting Dedicated COMSOL Server (Port 2037) ===')
    comsol_proc = subprocess.Popen(
        [r'D:\COMSOL60\Multiphysics\bin\win64\comsolmphserver.exe', '-port', '2037', '-silent'],
        cwd=WORK_DIR,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )
    if not wait_port(2037, timeout=30.0):
        comsol_proc.kill()
        raise RuntimeError('Dedicated COMSOL Server failed to bind port 2037 within 30s!')
    time.sleep(2.0)
    print('[READY] Dedicated COMSOL Server listening on port 2037.')

    print('=== [LAUNCH] Starting Persistent MATLAB-COMSOL Worker ===')
    worker_script = os.path.join(WORK_DIR, 'comsol_tpe_worker.m')
    worker_proc = subprocess.Popen(
        [r'D:\MATLAB\R2022b\bin\matlab.exe', '-batch', f"run('{worker_script}');"],
        cwd=WORK_DIR,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True
    )

    t0 = time.time()
    while not os.path.exists(READY_FILE):
        if worker_proc.poll() is not None:
            out, _ = worker_proc.communicate()
            comsol_proc.kill()
            raise RuntimeError(f'MATLAB worker exited prematurely!\n{out}')
        if time.time() - t0 > 180:
            worker_proc.kill()
            comsol_proc.kill()
            raise TimeoutError('Timed out waiting for MATLAB worker readiness (180s).')
        time.sleep(0.5)
    print(f'[READY] MATLAB-COMSOL worker ready in {time.time() - t0:.1f}s!')

    records = []
    best_cache = {'loss': float('inf'), 'T': None, 'P': None, 'params': None}

    try:
        optuna.logging.set_verbosity(optuna.logging.WARNING)
        sampler = optuna.samplers.TPESampler(seed=42, n_startup_trials=12, multivariate=True)
        study = optuna.create_study(direction='minimize', sampler=sampler)

        def objective(trial):
            beta_clog  = trial.suggest_float('beta_clog',  0.05, 0.98)
            z_clog     = trial.suggest_float('z_clog',     0.80, 4.10)
            L_clog     = trial.suggest_float('L_clog',     0.50, 2.20)
            alpha_skew = trial.suggest_float('alpha_skew', -0.65, 0.65)

            req = {
                'trial_id':   trial.number,
                'beta_clog':  beta_clog,
                'z_clog':     z_clog,
                'L_clog':     L_clog,
                'alpha_skew': alpha_skew,
                'save_best':  False,
            }
            resp = send_worker_request(req)
            if resp.get('status') != 'ok':
                err_msg = resp.get('error_msg', '')
                print(f'[WARN] Trial {trial.number} error: {err_msg}', flush=True)
                if 'Not connected' in err_msg:
                    raise RuntimeError(f'COMSOL Server disconnected on trial {trial.number}: {err_msg}')
                return 1e4

            T_pred = np.array(resp['T_sensors'], dtype=float)
            P_pred = np.array(resp['P_sensors'], dtype=float)

            t_rmse = float(np.sqrt(np.mean((T_pred - T_true)**2)))
            p_rmse = float(np.sqrt(np.mean((P_pred - P_true)**2)))
            # Dimensionless combined loss: 1.0 degC temperature error ~ 10 Pa pressure error
            loss = float(np.sqrt((t_rmse / 1.5)**2 + (p_rmse / 15.0)**2))

            rec = {
                'trial_id':   trial.number,
                'beta_clog':  beta_clog,
                'z_clog':     z_clog,
                'L_clog':     L_clog,
                'alpha_skew': alpha_skew,
                'loss':       loss,
                't_rmse_C':   t_rmse,
                'p_rmse_Pa':  p_rmse,
                'dp_max':     resp['dp_max'],
                'Ts_max':     resp['Ts_max'],
                't_solve':    resp['t_solve'],
            }
            records.append(rec)
            pd.DataFrame(records).to_csv(CSV_FILE, index=False, encoding='utf-8-sig')

            if loss < best_cache['loss']:
                best_cache['loss']   = loss
                best_cache['T']      = T_pred
                best_cache['P']      = P_pred
                best_cache['params'] = {
                    'beta_clog': beta_clog, 'z_clog': z_clog,
                    'L_clog': L_clog, 'alpha_skew': alpha_skew
                }
            print(f'[TPE {trial.number+1:02d}/45] loss={loss:.4f} (T_rmse={t_rmse:.2f}C, P_rmse={p_rmse:.1f}Pa) | '
                  f'beta={beta_clog:.3f} z={z_clog:.2f} L={L_clog:.2f} alpha={alpha_skew:+.3f} | '
                  f't={resp["t_solve"]:.1f}s | best={best_cache["loss"]:.4f}', flush=True)
            return loss

        study.optimize(objective, n_trials=45)

        print('\n=== [FINAL] Saving Best Reconstructed Model & Rendering Report ===')
        bp = best_cache['params']
        print(f'True Params:      beta={TRUE_PARAMS["beta_clog"]:.3f}, z={TRUE_PARAMS["z_clog"]:.2f}, '
              f'L={TRUE_PARAMS["L_clog"]:.2f}, alpha={TRUE_PARAMS["alpha_skew"]:+.3f}')
        print(f'Inverted Params:  beta={bp["beta_clog"]:.3f}, z={bp["z_clog"]:.2f}, '
              f'L={bp["L_clog"]:.2f}, alpha={bp["alpha_skew"]:+.3f}')

        final_req = {
            'trial_id':   999,
            'beta_clog':  bp['beta_clog'],
            'z_clog':     bp['z_clog'],
            'L_clog':     bp['L_clog'],
            'alpha_skew': bp['alpha_skew'],
            'save_best':  True,
        }
        send_worker_request(final_req)

    finally:
        print('=== [SHUTDOWN] Stopping MATLAB Worker & Dedicated COMSOL Server ===')
        try:
            send_worker_request({'stop': True})
            worker_proc.wait(timeout=20)
        except Exception:
            worker_proc.kill()
        try:
            comsol_proc.terminate()
            comsol_proc.wait(timeout=10)
        except Exception:
            comsol_proc.kill()

    df = pd.DataFrame(records)
    render_report(df, T_true, P_true, best_cache['T'], best_cache['P'], best_cache['params'], gt_mat)
    print('=== [ALL DONE] TPE Fault Inversion Pipeline Completed Successfully! ===')


if __name__ == '__main__':
    main()
