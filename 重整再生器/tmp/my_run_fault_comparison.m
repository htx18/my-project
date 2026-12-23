% my_run_fault_comparison.m
% Master pipeline demonstrating the 4 modular MATLAB functions:
%   1. inspect_model_dag(model, outTxt)
%   2. apply_cone_geometry_and_rebind(model, geomParams)
%   3. set_operating_and_fault_conditions(model, dcsParams, faultParams)
%   4. solve_and_verify_regenerator(model, meshHauto, outMph, outMat, outPng)
% Compares Normal Conical Operation vs. Johnson Screen Clogging + Catalyst Maldistribution.

workDir = 'd:\资料-重整\学习资料\重整再生器\tmp';
cd(workDir);
diary(fullfile(workDir, 'my_run_fault_comparison.log'));

addpath('D:\COMSOL60\Multiphysics\mli');
addpath(workDir);
try mphstart('localhost', 2036); catch; end

fprintf('=== [STEP 1] Loading Base Model & Running Arbitrary-Depth Recursive Inspection ===\n');
model = mphload(fullfile(workDir, 'Regenerator14.mph'));
snap_base = inspect_model_dag(model, fullfile(workDir, 'my_full_recursive_dag.txt'));
fprintf('Exported %d DAG nodes to my_full_recursive_dag.txt\n', length(snap_base));

fprintf('\n=== [STEP 2] Applying Conical Geometry & 4-Layer Explicit Re-anchoring ===\n');
geomParams = struct('H_bed', 4.84, 'R_out', 1.25, 'R_in_top', 1.00, 'R_in_bot', 0.75);
bndMap = apply_cone_geometry_and_rebind(model, geomParams);

dcsParams = struct( ...
    'M_cat',      '1100[kg/h]', ...
    'Q_gas_std',  '18000[m^3/h]', ...
    'T_gas_in1',  '476.9[degC]', ...
    'y_O2_in1',   '0.0067', ...
    'T_solid_in', '440[degC]', ...
    'w_coke_in',  '0.038', ...
    'P_abs',      '0.35[MPa]');

% -------------------------------------------------------------------------
% CASE A: Normal Operation (Clean Screen beta_clog=0, Uniform Flow alpha_skew=0)
% -------------------------------------------------------------------------
fprintf('\n=== [STEP 3A] Solving CASE A: Normal Conical Operation (Sparse Mesh hauto=5) ===\n');
fault_normal = struct('beta_clog', 0.0, 'z_clog', 2.60, 'L_clog', 1.30, 'dr_clog', 0.16, 'alpha_skew', 0.0);
set_operating_and_fault_conditions(model, dcsParams, fault_normal);
res_norm = solve_and_verify_regenerator(model, 5, ...
    fullfile(workDir, 'my_cone_normal_sparse.mph'), ...
    fullfile(workDir, 'my_cone_normal_sparse.mat'), '');

% -------------------------------------------------------------------------
% CASE B: Fault Operation (Johnson Screen Clogging 92% at z=2.6m + Radial Skew 0.45)
% -------------------------------------------------------------------------
fprintf('\n=== [STEP 3B] Solving CASE B: Johnson Screen Clogging (92%%) + Catalyst Maldistribution (0.45) ===\n');
fault_abn = struct('beta_clog', 0.92, 'z_clog', 2.60, 'L_clog', 1.30, 'dr_clog', 0.16, 'alpha_skew', 0.45);
set_operating_and_fault_conditions(model, dcsParams, fault_abn);
res_fault = solve_and_verify_regenerator(model, 5, ...
    fullfile(workDir, 'my_cone_fault_sparse.mph'), ...
    fullfile(workDir, 'my_cone_fault_sparse.mat'), ...
    fullfile(workDir, 'my_cone_fault_6fields.png'));

% -------------------------------------------------------------------------
% STEP 4: Render Side-by-Side Comparison Plot (Normal vs. Fault)
% -------------------------------------------------------------------------
fprintf('\n=== [STEP 4] Rendering Side-by-Side Comparison Plot (Normal vs. Fault) ===\n');
H_bed = 4.84; R_out = 1.25; R_in_bot = 0.75; R_in_top = 1.00;
xi_vec = linspace(0, 1, 150);
z_vec  = linspace(0, H_bed, 300);
[XI, Z] = meshgrid(xi_vec, z_vec);
R_in_Z = R_in_bot + (R_in_top - R_in_bot) .* (Z ./ H_bed);
R = R_in_Z + XI .* (R_out - R_in_Z);

poly_r = [R_in_bot, R_out, R_out, R_in_top, R_in_bot];
poly_z = [0, 0, H_bed, H_bed, 0];

fig = figure('Visible', 'off', 'Color', 'w', 'Position', [50, 50, 1800, 920]);
tlo = tiledlayout(fig, 2, 4, 'TileSpacing', 'compact', 'Padding', 'compact');
title(tlo, '云南单段圆台再生器：正常理想工况 vs. 约翰逊网局部堵塞(92%) + 催化剂径向偏流(45%) 对比云图', ...
    'FontSize', 15, 'FontWeight', 'bold');

cases = {res_norm, '【正常工况】'; res_fault, '【筛网堵塞+偏流故障】'};
col_titles = {
    '固相催化剂温度 T_s (°C)', ...
    '催化剂积碳率 w_{coke} (wt%)', ...
    '床层表压分布 p (Pa)', ...
    '固相下落速度 u_z (mm/s)'
};
col_fields = {'Ts_C', 'coke_wt', 'p_Pa', 'uz_mms'};

for row = 1:2
    rc = cases{row, 1};
    prefix = cases{row, 2};
    for col = 1:4
        idx = (row - 1)*4 + col;
        ax = nexttile(tlo, idx); hold(ax, 'on');
        val = rc.(col_fields{col});
        F = scatteredInterpolant(rc.r, rc.z, val, 'linear', 'nearest');
        V = F(R, Z);
        surf(ax, R, Z, zeros(size(R)), V, 'EdgeColor', 'none', 'FaceColor', 'interp');
        view(ax, 2);
        if max(val) - min(val) > 1e-9
            contour(ax, R, Z, V, 8, 'LineColor', [0.15 0.15 0.15], 'LineWidth', 0.5);
        end
        plot(ax, poly_r, poly_z, 'k-', 'LineWidth', 1.6);
        
        % Highlight clogged screen zone on Row 2
        if row == 2
            z1 = 2.60 - 1.30/2; z2 = 2.60 + 1.30/2;
            r1 = R_in_bot + (R_in_top - R_in_bot)*(z1/H_bed);
            r2 = R_in_bot + (R_in_top - R_in_bot)*(z2/H_bed);
            plot(ax, [r1, r2], [z1, z2], 'r-', 'LineWidth', 4.0);
        end
        
        title(ax, [prefix ' ' col_titles{col}], 'FontSize', 10.5, 'FontWeight', 'bold');
        if col == 2
            out_coke = mean(rc.coke_wt(rc.z < 0.05));
            subtitle(ax, sprintf('Min: %.3f | Max: %.2f | 底面出口残炭均值: %.3f%%', min(val), max(val), out_coke), 'FontSize', 9);
        elseif col == 3
            subtitle(ax, sprintf('床层最大压降 \\DeltaP = %.1f Pa', max(val)-min(val)), 'FontSize', 9.5);
        else
            subtitle(ax, sprintf('Min: %.3g | Max: %.3g', min(val), max(val)), 'FontSize', 9);
        end
        xlabel(ax, '径向 r (m)'); ylabel(ax, '轴向 z (m)');
        xlim(ax, [0.70, 1.30]); ylim(ax, [-0.1, 5.0]);
        colormap(ax, 'turbo'); colorbar(ax); grid(ax, 'on'); box(ax, 'on');
    end
end

cmpPng = fullfile(workDir, 'my_yunnan_fault_comparison.png');
exportgraphics(fig, cmpPng, 'Resolution', 210);
close(fig);
fprintf('[DONE] Saved comparison figure to: %s\n', cmpPng);
diary off;
exit;
