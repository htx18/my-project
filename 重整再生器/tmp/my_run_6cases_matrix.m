% my_run_6cases_matrix.m
% Solves and renders a 4x6 matrix comparing 6 distinct operating & fault cases:
%   Col 1: 【工况1】基准正常无故障 (beta=0, alpha=0) - Reused
%   Col 2: 【工况2】中段筛网局部堵塞 (beta=0.92, z=2.6m, L=1.3m, alpha=0)
%   Col 3: 【工况3】顶段筛网局部堵塞 (beta=0.92, z=3.9m, L=1.2m, alpha=0)
%   Col 4: 【工况4】催化剂正向偏流 (外快内慢, beta=0, alpha=+0.45)
%   Col 5: 【工况5】催化剂反向偏流 (内快外慢, beta=0, alpha=-0.45)
%   Col 6: 【工况6】筛网堵塞+偏流复合故障 (beta=0.92, alpha=+0.45) - Reused
%
% Rows:
%   Row 1: 固相催化剂温度 T_s (°C)
%   Row 2: 催化剂积碳率 w_{coke} (wt%)
%   Row 3: 床层表压分布 p (Pa)
%   Row 4: 固相下落速度 u_z (mm/s)

workDir = 'd:\资料-重整\学习资料\重整再生器\tmp';
cd(workDir);
diary(fullfile(workDir, 'my_run_6cases_matrix.log'));

addpath('D:\COMSOL60\Multiphysics\mli');
addpath(workDir);
try mphstart('localhost', 2036); catch; end

% 1. Load Reused Cases (Case 1 & Case 6)
fprintf('=== [STEP 1] Loading pre-calculated Case 1 (Normal) and Case 6 (Clog+Skew) ===\n');
c1_data = load(fullfile(workDir, 'my_cone_normal_sparse.mat'));
res_case1 = c1_data.res;
c6_data = load(fullfile(workDir, 'my_cone_fault_sparse.mat'));
res_case6 = c6_data.res;

% 2. Load Model & Setup Solver
fprintf('\n=== [STEP 2] Loading Conical Sparse Model for Remaining 4 Cases ===\n');
model = mphload(fullfile(workDir, 'my_cone_normal_sparse.mph'));

dcsParams = struct( ...
    'M_cat',      '1100[kg/h]', ...
    'Q_gas_std',  '18000[m^3/h]', ...
    'T_gas_in1',  '476.9[degC]', ...
    'y_O2_in1',   '0.0067', ...
    'T_solid_in', '440[degC]', ...
    'w_coke_in',  '0.038', ...
    'P_abs',      '0.35[MPa]');

% Case 2: Middle Screen Clogging (beta=0.92, z=2.6, L=1.3, alpha=0)
fprintf('\n=== [STEP 3] Solving Case 2: Middle Screen Clogging (beta=0.92, z=2.6m) ===\n');
fault2 = struct('beta_clog', 0.92, 'z_clog', 2.60, 'L_clog', 1.30, 'dr_clog', 0.16, 'alpha_skew', 0.0);
set_operating_and_fault_conditions(model, dcsParams, fault2);
res_case2 = solve_and_verify_regenerator(model, 5, '', fullfile(workDir, 'my_cone_case2_screen_mid.mat'), '');

% Case 3: Top Screen Clogging (beta=0.92, z=3.9, L=1.2, alpha=0)
fprintf('\n=== [STEP 4] Solving Case 3: Top Screen Clogging (beta=0.92, z=3.9m) ===\n');
fault3 = struct('beta_clog', 0.92, 'z_clog', 3.90, 'L_clog', 1.20, 'dr_clog', 0.16, 'alpha_skew', 0.0);
set_operating_and_fault_conditions(model, dcsParams, fault3);
res_case3 = solve_and_verify_regenerator(model, 5, '', fullfile(workDir, 'my_cone_case3_screen_top.mat'), '');

% Case 4: Positive Catalyst Maldistribution (alpha=+0.45, outer fast, inner slow)
fprintf('\n=== [STEP 5] Solving Case 4: Positive Catalyst Skew (alpha=+0.45) ===\n');
fault4 = struct('beta_clog', 0.0, 'z_clog', 2.60, 'L_clog', 1.30, 'dr_clog', 0.16, 'alpha_skew', 0.45);
set_operating_and_fault_conditions(model, dcsParams, fault4);
res_case4 = solve_and_verify_regenerator(model, 5, '', fullfile(workDir, 'my_cone_case4_skew_pos.mat'), '');

% Case 5: Negative Catalyst Maldistribution (alpha=-0.45, inner fast, outer slow)
fprintf('\n=== [STEP 6] Solving Case 5: Negative Catalyst Skew (alpha=-0.45) ===\n');
fault5 = struct('beta_clog', 0.0, 'z_clog', 2.60, 'L_clog', 1.30, 'dr_clog', 0.16, 'alpha_skew', -0.45);
set_operating_and_fault_conditions(model, dcsParams, fault5);
res_case5 = solve_and_verify_regenerator(model, 5, '', fullfile(workDir, 'my_cone_case5_skew_neg.mat'), '');

% 3. Build Full 4x6 Visualization Matrix
fprintf('\n=== [STEP 7] Rendering 4x6 Matrix Visualization Plot ===\n');
all_cases = {
    res_case1, '【工况1】基准正常无故障',         [0, 0, 0, 0];
    res_case2, '【工况2】中段筛网堵塞(z=2.6m)',    [2.60, 1.30, 0.92, 0];
    res_case3, '【工况3】顶段筛网堵塞(z=3.9m)',    [3.90, 1.20, 0.92, 0];
    res_case4, '【工况4】偏流(外快内慢 \\alpha=+0.45)', [0, 0, 0, 0.45];
    res_case5, '【工况5】反向偏流(内快外慢 \\alpha=-0.45)', [0, 0, 0, -0.45];
    res_case6, '【工况6】筛网堵塞+偏流复合',       [2.60, 1.30, 0.92, 0.45]
};

H_bed = 4.84; R_out = 1.25; R_in_bot = 0.75; R_in_top = 1.00;
xi_vec = linspace(0, 1, 140);
z_vec  = linspace(0, H_bed, 280);
[XI, Z] = meshgrid(xi_vec, z_vec);
R_in_Z = R_in_bot + (R_in_top - R_in_bot) .* (Z ./ H_bed);
R = R_in_Z + XI .* (R_out - R_in_Z);

poly_r = [R_in_bot, R_out, R_out, R_in_top, R_in_bot];
poly_z = [0, 0, H_bed, H_bed, 0];

row_fields = {'Ts_C', 'coke_wt', 'p_Pa', 'uz_mms'};
row_names  = {
    '固相催化剂温度 T_s (°C)', ...
    '催化剂积碳率 w_{coke} (wt%)', ...
    '床层表压分布 p (Pa)', ...
    '固相下落速度 u_z (mm/s)'
};
row_clims = {
    [440, 515], ...   % Ts
    [0.0, 3.8], ...   % Coke wt%
    [], ...           % Pressure: dynamic per row or local
    [-0.48, -0.05]    % uz
};

fig = figure('Visible', 'off', 'Color', 'w', 'Position', [20, 20, 2500, 1550]);
tlo = tiledlayout(fig, 4, 6, 'TileSpacing', 'compact', 'Padding', 'compact');
title(tlo, '云南单段圆台重整再生器：正常工况与五类典型故障机制 4\times6 物理场特征对比矩阵', ...
    'FontSize', 16, 'FontWeight', 'bold');

for r_idx = 1:4
    fld = row_fields{r_idx};
    clim_val = row_clims{r_idx};
    
    for c_idx = 1:6
        tile_num = (r_idx - 1)*6 + c_idx;
        ax = nexttile(tlo, tile_num); hold(ax, 'on');
        
        rc = all_cases{c_idx, 1};
        c_title = all_cases{c_idx, 2};
        c_meta  = all_cases{c_idx, 3}; % [z_clog, L_clog, beta_clog, alpha_skew]
        
        val = rc.(fld);
        F = scatteredInterpolant(rc.r, rc.z, val, 'linear', 'nearest');
        V = F(R, Z);
        
        surf(ax, R, Z, zeros(size(R)), V, 'EdgeColor', 'none', 'FaceColor', 'interp');
        view(ax, 2);
        
        if max(val) - min(val) > 1e-9
            contour(ax, R, Z, V, 7, 'LineColor', [0.2 0.2 0.2], 'LineWidth', 0.4);
        end
        plot(ax, poly_r, poly_z, 'k-', 'LineWidth', 1.4);
        
        % Mark clogged screen segment with red line
        if c_meta(3) > 0
            zc = c_meta(1); Lc = c_meta(2);
            z1 = max(0, zc - Lc/2); z2 = min(H_bed, zc + Lc/2);
            r1 = R_in_bot + (R_in_top - R_in_bot)*(z1/H_bed);
            r2 = R_in_bot + (R_in_top - R_in_bot)*(z2/H_bed);
            plot(ax, [r1, r2], [z1, z2], 'r-', 'LineWidth', 3.5);
        end
        
        % Subplot Title & Annotations
        if r_idx == 1
            title(ax, c_title, 'FontSize', 10.5, 'FontWeight', 'bold');
            subtitle(ax, sprintf('T_{s,max}=%.1f°C | \\DeltaT=%.1f°C', max(val), max(val)-440), 'FontSize', 8.5);
        elseif r_idx == 2
            out_coke = mean(rc.coke_wt(rc.z < 0.05));
            subtitle(ax, sprintf('出口残炭: %.3f%% | 最低炭: %.3f%%', out_coke, min(val)), 'FontSize', 8.5);
        elseif r_idx == 3
            dp = max(val) - min(val);
            subtitle(ax, sprintf('床层总压降 \\DeltaP = %.1f Pa', dp), 'FontSize', 8.5);
        elseif r_idx == 4
            subtitle(ax, sprintf('u_z \\in [%.3f, %.3f] mm/s', min(val), max(val)), 'FontSize', 8.5);
        end
        
        if c_idx == 1
            ylabel(ax, row_names{r_idx}, 'FontSize', 11, 'FontWeight', 'bold');
        end
        if r_idx == 4
            xlabel(ax, 'r (m)', 'FontSize', 9.5);
        end
        
        xlim(ax, [0.70, 1.30]); ylim(ax, [-0.1, 5.0]);
        if ~isempty(clim_val)
            caxis(ax, clim_val);
        end
        colormap(ax, 'turbo'); colorbar(ax, 'FontSize', 8);
        grid(ax, 'on'); box(ax, 'on');
    end
end

outPng = fullfile(workDir, 'my_yunnan_4x6_fault_matrix.png');
exportgraphics(fig, outPng, 'Resolution', 190);
close(fig);
fprintf('[DONE] 4x6 Matrix plot saved to: %s\n', outPng);

diary off;
exit;
