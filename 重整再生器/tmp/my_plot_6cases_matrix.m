% my_plot_6cases_matrix.m
% Re-plots the 4x6 fault matrix from saved .mat files with polished typography and padding.

workDir = 'd:\资料-重整\学习资料\重整再生器\tmp';
cd(workDir);

fprintf('Loading 6 saved cases from .mat files...\n');
c1 = load(fullfile(workDir, 'my_cone_normal_sparse.mat'));   res1 = c1.res;
c2 = load(fullfile(workDir, 'my_cone_case2_screen_mid.mat')); res2 = c2.res;
c3 = load(fullfile(workDir, 'my_cone_case3_screen_top.mat')); res3 = c3.res;
c4 = load(fullfile(workDir, 'my_cone_case4_skew_pos.mat'));   res4 = c4.res;
c5 = load(fullfile(workDir, 'my_cone_case5_skew_neg.mat'));   res5 = c5.res;
c6 = load(fullfile(workDir, 'my_cone_fault_sparse.mat'));      res6 = c6.res;

all_cases = {
    res1, '【工况1】基准正常',         [0, 0, 0, 0];
    res2, '【工况2】中段筛网堵塞',     [2.60, 1.30, 0.92, 0];
    res3, '【工况3】顶段筛网堵塞',     [3.90, 1.20, 0.92, 0];
    res4, '【工况4】外快内慢偏流',     [0, 0, 0, 0.45];
    res5, '【工况5】内快外慢偏流',     [0, 0, 0, -0.45];
    res6, '【工况6】筛网堵塞+偏流',    [2.60, 1.30, 0.92, 0.45]
};

H_bed = 4.84; R_out = 1.25; R_in_bot = 0.75; R_in_top = 1.00;
xi_vec = linspace(0, 1, 150);
z_vec  = linspace(0, H_bed, 300);
[XI, Z] = meshgrid(xi_vec, z_vec);
R_in_Z = R_in_bot + (R_in_top - R_in_bot) .* (Z ./ H_bed);
R = R_in_Z + XI .* (R_out - R_in_Z);

poly_r = [R_in_bot, R_out, R_out, R_in_top, R_in_bot];
poly_z = [0, 0, H_bed, H_bed, 0];

row_fields = {'Ts_C', 'coke_wt', 'p_Pa', 'uz_mms'};
row_names  = {
    '催化剂温度 T_s (°C)', ...
    '积碳率 w_{coke} (wt%)', ...
    '床层表压 p (Pa)', ...
    '下落速度 u_z (mm/s)'
};
row_clims = {
    [440, 515], ...   % Ts
    [0.0, 3.8], ...   % Coke wt%
    [], ...           % Pressure: dynamic per row or local
    [-0.48, -0.05]    % uz
};

fig = figure('Visible', 'off', 'Color', 'w', 'Position', [10, 10, 2600, 1600]);
tlo = tiledlayout(fig, 4, 6, 'TileSpacing', 'loose', 'Padding', 'loose');
title(tlo, '云南单段圆台重整再生器：正常工况与五类典型故障机制 4\times6 物理场特征对比矩阵', ...
    'FontSize', 17, 'FontWeight', 'bold');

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
            plot(ax, [r1, r2], [z1, z2], 'r-', 'LineWidth', 3.8);
        end
        
        % Subplot Title & Annotations
        if r_idx == 1
            title(ax, c_title, 'FontSize', 11.5, 'FontWeight', 'bold');
            subtitle(ax, sprintf('T_{max}=%.1f°C | \\DeltaT=%.1f°C', max(val), max(val)-440), 'FontSize', 9);
        elseif r_idx == 2
            out_coke = mean(rc.coke_wt(rc.z < 0.05));
            subtitle(ax, sprintf('出口残炭: %.3f%%', out_coke), 'FontSize', 9);
        elseif r_idx == 3
            dp = max(val) - min(val);
            subtitle(ax, sprintf('\\DeltaP = %.1f Pa', dp), 'FontSize', 9.5, 'FontWeight', 'bold');
        elseif r_idx == 4
            if c_meta(4) > 0
                flow_dir = '外壁较快/内壁滞留';
            elseif c_meta(4) < 0
                flow_dir = '内壁较快/外壁滞留';
            else
                flow_dir = '径向流动均匀';
            end
            subtitle(ax, flow_dir, 'FontSize', 9);
        end
        
        if c_idx == 1
            ylabel(ax, row_names{r_idx}, 'FontSize', 12, 'FontWeight', 'bold');
        end
        if r_idx == 4
            xlabel(ax, 'r (m)', 'FontSize', 10);
        end
        
        xlim(ax, [0.70, 1.30]); ylim(ax, [-0.1, 5.0]);
        if ~isempty(clim_val)
            caxis(ax, clim_val);
        end
        colormap(ax, 'turbo'); 
        cb = colorbar(ax, 'FontSize', 8);
        grid(ax, 'on'); box(ax, 'on');
    end
end

outPng = fullfile(workDir, 'my_yunnan_4x6_fault_matrix.png');
exportgraphics(fig, outPng, 'Resolution', 190);
close(fig);
fprintf('[DONE] Polished 4x6 Matrix plot saved to: %s\n', outPng);
