% my_plot_yunnan_cone.m
% Pure MATLAB post-processing script to plot 2D physical field contour maps
% of the Yunnan Single-Stage Conical Regenerator from my_yunnan_cone_final_res.mat

workDir = 'D:\资料-重整\学习资料\重整再生器\tmp';
matFile = fullfile(workDir, 'my_yunnan_cone_final_res.mat');
S = load(matFile);

% Extract node coordinates (r, z)
r_pts = double(S.d_T.p(1, :))';
z_pts = double(S.d_T.p(2, :))';

% Build body-fitted curvilinear grid (R, Z) matching the conical trapezoid:
% Bottom: z = 0,    r in [0.75, 1.25]
% Top:    z = 4.84, r in [1.00, 1.25]
H_bed = 4.84;
R_out = 1.25;
R_in_bot = 0.75;
R_in_top = 1.00;

xi_vec = linspace(0, 1, 160);
z_vec  = linspace(0, H_bed, 320);
[XI, Z] = meshgrid(xi_vec, z_vec);
R_in_Z = R_in_bot + (R_in_top - R_in_bot) .* (Z ./ H_bed);
R = R_in_Z + XI .* (R_out - R_in_Z);

% Prepare 6 physical fields
fields = {
    double(S.d_Ts.d1(:)) - 273.15,   '固相催化剂温度 T_s (°C)',      ' (°C)';
    double(S.d_Tf.d1(:)) - 273.15,   '气相烧焦气温度 T_f (°C)',      ' (°C)';
    double(S.d_coke.d1(:)) * 100,    '催化剂积碳率 w_{coke} (wt%)',  ' (wt%)';
    double(S.d_O2.d1(:)),            '氧气摩尔浓度 c_{O2} (mol/m^3)', ' (mol/m^3)';
    double(S.d_p.d1(:)),             '床层表压分布 p (Pa)',           ' (Pa)';
    double(S.d_uz.d1(:)) * 1000,     '变截面固相流速 u_z (mm/s)',     ' (mm/s)'
};

fig = figure('Visible', 'off', 'Color', 'w', 'Position', [80, 60, 1550, 920]);
tlo = tiledlayout(fig, 2, 3, 'TileSpacing', 'compact', 'Padding', 'compact');
title(tlo, '云南石化单段圆台形重整再生器 多物理场稳态分布云图 (MATLAB 原生后处理)', ...
    'FontSize', 15, 'FontWeight', 'bold');

poly_r = [R_in_bot, R_out, R_out, R_in_top, R_in_bot];
poly_z = [0,        0,     H_bed, H_bed,    0];

for k = 1:size(fields, 1)
    val = fields{k, 1};
    ttl = fields{k, 2};
    
    ax = nexttile(tlo, k);
    hold(ax, 'on');
    
    F = scatteredInterpolant(r_pts, z_pts, val, 'linear', 'nearest');
    V = F(R, Z);
    
    % Plot smooth surface on curvilinear conical grid
    surf(ax, R, Z, zeros(size(R)), V, 'EdgeColor', 'none', 'FaceColor', 'interp');
    view(ax, 2);
    
    % Overlay isolines
    if max(val) - min(val) > 1e-9
        contour(ax, R, Z, V, 8, 'LineColor', [0.15 0.15 0.15], 'LineWidth', 0.55);
    end
    
    % Draw exact conical trapezoid boundary outline
    plot(ax, poly_r, poly_z, 'k-', 'LineWidth', 1.6);
    
    % Annotate min/max values in subtitle
    subtitle(ax, sprintf('Min: %.3g | Max: %.3g', min(val), max(val)), 'FontSize', 10);
    title(ax, ttl, 'FontSize', 12, 'FontWeight', 'bold');
    xlabel(ax, '径向坐标 r (m)', 'FontSize', 10);
    ylabel(ax, '轴向高度 z (m)', 'FontSize', 10);
    
    xlim(ax, [0.70, 1.30]);
    ylim(ax, [-0.15, 5.00]);
    grid(ax, 'on');
    box(ax, 'on');
    
    colormap(ax, 'turbo');
    cb = colorbar(ax);
    cb.FontSize = 9;
end

outPng = fullfile(workDir, 'my_yunnan_cone_fields.png');
exportgraphics(fig, outPng, 'Resolution', 220);
close(fig);
fprintf('[DONE] Saved contour figure to: %s\n', outPng);
