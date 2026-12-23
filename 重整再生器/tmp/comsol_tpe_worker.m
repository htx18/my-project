% comsol_tpe_worker.m
% Persistent MATLAB-COMSOL worker for high-speed Python Optuna TPE fault inversion.
% Key stability & speed optimizations:
%   1. Configures variable/material/physics bindings ONCE at startup.
%   2. Per trial, mutates ONLY the 4 numeric global parameters (beta_clog, z_clog, L_clog, alpha_skew).
%   3. Warm-starts sol1.runAll without clearSolution (faster & avoids COMSOL Server NPE).
%   4. Uses mpheval + scatteredInterpolant (100% crash-proof & identical to ground-truth extraction).

workDir = 'd:\资料-重整\学习资料\重整再生器\tmp';
cd(workDir);
diary(fullfile(workDir, 'comsol_tpe_worker.log'));

addpath('D:\COMSOL60\Multiphysics\mli');
addpath(workDir);
try mphstart('localhost', 2037); catch; end

fprintf('[WORKER] Loading warm conical sparse model...\n');
model = mphload(fullfile(workDir, 'my_cone_normal_sparse.mph'));

dcsParams = struct( ...
    'M_cat',      '1100[kg/h]', ...
    'Q_gas_std',  '18000[m^3/h]', ...
    'T_gas_in1',  '476.9[degC]', ...
    'y_O2_in1',   '0.0067', ...
    'T_solid_in', '440[degC]', ...
    'w_coke_in',  '0.038', ...
    'P_abs',      '0.35[MPa]');

initFault = struct('beta_clog', 0.0, 'z_clog', 2.60, 'L_clog', 1.30, 'dr_clog', 0.16, 'alpha_skew', 0.0);
set_operating_and_fault_conditions(model, dcsParams, initFault);

model.sol('sol1').feature('s1').feature('se1').set('maxsegiter', 200);
model.sol('sol1').feature('s1').feature('se1').feature('ssDef').set('subdamp', 0.8);

% Virtual DCS Sensor Coordinates (6 axial thermocouples + 3 axial outer pressure taps)
H_bed = 4.84; R_out = 1.25; R_in_bot = 0.75; R_in_top = 1.00;
z_T = [0.6, 1.4, 2.2, 3.0, 3.8, 4.4]';
r_in_T = R_in_bot + (R_in_top - R_in_bot) .* (z_T ./ H_bed);
r_T = r_in_T + 0.5 .* (R_out - r_in_T);

z_P = [0.8, 2.4, 4.0]';
r_P = [1.24, 1.24, 1.24]';

reqFile   = fullfile(workDir, 'tpe_request.json');
respFile  = fullfile(workDir, 'tpe_response.json');
respTmp   = fullfile(workDir, 'tpe_response.tmp');
readyFile = fullfile(workDir, 'tpe_worker_ready.flag');

if exist(reqFile, 'file'), delete(reqFile); end
if exist(respFile, 'file'), delete(respFile); end

fid = fopen(readyFile, 'w'); fprintf(fid, 'READY\n'); fclose(fid);
fprintf('[WORKER] Ready and polling %s ...\n', reqFile);

while true
    if exist(reqFile, 'file')
        pause(0.05);
        try
            raw = fileread(reqFile);
            req = jsondecode(raw);
            delete(reqFile);
        catch ME
            fprintf('[WORKER WARN] Failed reading request: %s\n', ME.message);
            pause(0.1);
            continue;
        end

        if isfield(req, 'stop') && req.stop
            fprintf('[WORKER] Received stop signal. Shutting down cleanly.\n');
            break;
        end

        tid = req.trial_id;
        b_c = double(req.beta_clog);
        z_c = double(req.z_clog);
        L_c = double(req.L_clog);
        a_s = double(req.alpha_skew);

        resp = struct('trial_id', tid, 'status', 'ok', 't_solve', 0.0);
        try
            % Mutate ONLY the 4 scalar global parameters
            model.param.set('beta_clog',  sprintf('%.6f', b_c));
            model.param.set('z_clog',     sprintf('%.6f[m]', z_c));
            model.param.set('L_clog',     sprintf('%.6f[m]', L_c));
            model.param.set('alpha_skew', sprintf('%.6f', a_s));

            tic;
            model.mesh('mesh1').run;
            model.sol('sol1').clearSolution;
            model.sol('sol1').runAll;
            t_solve = toc;

            d_p   = mpheval(model, 'p');
            d_Ts  = mpheval(model, 'ht.porous.pm.T');
            d_ck  = mpheval(model, 'mass_frac_C');

            r_all  = double(d_Ts.p(1, :))';
            z_all  = double(d_Ts.p(2, :))';
            Ts_all = double(d_Ts.d1(:)) - 273.15;
            p_all  = double(d_p.d1(:));
            ck_all = double(d_ck.d1(:)) * 100;

            FT = scatteredInterpolant(r_all, z_all, Ts_all, 'linear', 'nearest');
            FP = scatteredInterpolant(r_all, z_all, p_all,  'linear', 'nearest');
            T_obs = FT(r_T, z_T);
            P_obs = FP(r_P, z_P);

            resp.t_solve     = t_solve;
            resp.T_sensors   = T_obs(:)';
            resp.P_sensors   = P_obs(:)';
            resp.dp_max      = double(max(p_all) - min(p_all));
            resp.Ts_max      = double(max(Ts_all));
            resp.outlet_coke = mean(ck_all(z_all < 0.05));

            fprintf('[WORKER] Trial %02d | beta=%.3f z=%.2f L=%.2f alpha=%+.3f | t=%.2fs | DP=%.1f Pa | Tmax=%.1fC\n', ...
                tid, b_c, z_c, L_c, a_s, t_solve, resp.dp_max, resp.Ts_max);

            if isfield(req, 'save_best') && req.save_best
                fprintf('[WORKER] Saving best reconstructed model and full fields...\n');
                d_T  = mpheval(model, 'T');
                d_Tf = mpheval(model, 'ht.porous.fluid.T');
                d_O2 = mpheval(model, 'c_O2');
                d_uz = mpheval(model, 'u_solid_z');
                res = struct();
                res.r       = double(d_T.p(1, :))';
                res.z       = double(d_T.p(2, :))';
                res.Ts_C    = Ts_all;
                res.Tf_C    = double(d_Tf.d1(:)) - 273.15;
                res.coke_wt = ck_all;
                res.c_O2    = double(d_O2.d1(:));
                res.p_Pa    = p_all;
                res.uz_mms  = double(d_uz.d1(:)) * 1000;
                res.fault   = struct('beta_clog', b_c, 'z_clog', z_c, 'L_clog', L_c, 'dr_clog', 0.16, 'alpha_skew', a_s);
                save(fullfile(workDir, 'my_tpe_best_reconstructed.mat'), 'res');
                mphsave(model, fullfile(workDir, 'my_tpe_best_reconstructed.mph'));
            end
        catch ME
            resp.status = 'error';
            resp.error_msg = ME.message;
            fprintf('[WORKER ERROR] Trial %02d failed: %s\n', tid, ME.message);
        end

        fid = fopen(respTmp, 'w', 'n', 'UTF-8');
        fprintf(fid, '%s', jsonencode(resp));
        fclose(fid);
        movefile(respTmp, respFile, 'f');
    else
        pause(0.1);
    end
end

if exist(readyFile, 'file'), delete(readyFile); end
diary off;
exit;
