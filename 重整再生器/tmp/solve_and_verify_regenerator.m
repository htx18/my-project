function res = solve_and_verify_regenerator(model, meshHauto, outMphPath, outMatPath, outPngPath)
% SOLVE_AND_VERIFY_REGENERATOR Builds sparse/target mesh, clears stale solution,
% runs segregated steady-state solver, verifies physical self-consistency,
% and exports .mph, .mat, and optional .png contour plots.
%   meshHauto: 1 (Extremely fine) .. 5 (Normal, fast ~8s) .. 9 (Extremely coarse)

if nargin < 2 || isempty(meshHauto)
    meshHauto = 5; % Default sparse/normal mesh for fast (<10s) iteration
end

% 1. Configure mesh density & build mesh
try
    model.mesh('mesh1').feature('size').set('hauto', meshHauto);
catch
end
model.mesh('mesh1').run;
numElem = model.mesh('mesh1').getNumElem;

% 2. Clear solution cache & solve
model.sol('sol1').clearSolution;
model.sol('sol1').feature('s1').feature('se1').set('maxsegiter', 200);
model.sol('sol1').feature('s1').feature('se1').feature('ssDef').set('subdamp', 0.8);

tic;
model.sol('sol1').runAll;
t_solve = toc;

u_vec = model.sol('sol1').getU;
nDofs = length(u_vec);

% 3. Extract key physical fields
d_T    = mpheval(model, 'T');
d_Ts   = mpheval(model, 'ht.porous.pm.T');
d_Tf   = mpheval(model, 'ht.porous.fluid.T');
d_coke = mpheval(model, 'mass_frac_C');
d_O2   = mpheval(model, 'c_O2');
d_p    = mpheval(model, 'p');
d_uz   = mpheval(model, 'u_solid_z');
d_U    = mpheval(model, 'dl.U');
d_perm = mpheval(model, 'f_perm_clog');

% 4. Automated Physical Sanity Assertions
assert(nDofs > 1000, sprintf('[VERIFY FAIL] DOFs too small (%d). Check mesh1.map1 selection!', nDofs));
assert(max(d_Ts.d1) > 760, sprintf('[VERIFY FAIL] No combustion temperature rise (max Ts = %.2f K)!', max(d_Ts.d1)));
assert(min(d_coke.d1) < 0.01, sprintf('[VERIFY FAIL] Coke did not burn off (min w_coke = %.4f)!', min(d_coke.d1)));

res = struct();
res.numElem = numElem;
res.nDofs   = nDofs;
res.t_solve = t_solve;
res.r       = double(d_T.p(1, :))';
res.z       = double(d_T.p(2, :))';
res.Ts_C    = double(d_Ts.d1(:)) - 273.15;
res.Tf_C    = double(d_Tf.d1(:)) - 273.15;
res.coke_wt = double(d_coke.d1(:)) * 100;
res.c_O2    = double(d_O2.d1(:));
res.p_Pa    = double(d_p.d1(:));
res.uz_mms  = double(d_uz.d1(:)) * 1000;
res.U_gas   = double(d_U.d1(:));
res.f_perm  = double(d_perm.d1(:));

fprintf('[VERIFY PASS] Solved in %.2fs | Elem=%d | DOFs=%d | Ts=[%.1f, %.1f]C | DP=%.1f Pa | Outlet Coke=%.3f wt%%\n', ...
    t_solve, numElem, nDofs, min(res.Ts_C), max(res.Ts_C), max(res.p_Pa)-min(res.p_Pa), ...
    mean(res.coke_wt(res.z < 0.05)));

if nargin >= 3 && ~isempty(outMphPath)
    mphsave(model, outMphPath);
end
if nargin >= 4 && ~isempty(outMatPath)
    save(outMatPath, 'res', 'd_T', 'd_Ts', 'd_Tf', 'd_coke', 'd_O2', 'd_p', 'd_uz', 'd_U', 'd_perm');
end
if nargin >= 5 && ~isempty(outPngPath)
    plot_single_regenerator_fields(res, outPngPath);
end
end

function plot_single_regenerator_fields(res, outPngPath)
H_bed = max(res.z); R_out = max(res.r);
R_in_bot = min(res.r(res.z < 0.05));
R_in_top = min(res.r(res.z > H_bed - 0.05));

xi_vec = linspace(0, 1, 140);
z_vec  = linspace(0, H_bed, 280);
[XI, Z] = meshgrid(xi_vec, z_vec);
R_in_Z = R_in_bot + (R_in_top - R_in_bot) .* (Z ./ H_bed);
R = R_in_Z + XI .* (R_out - R_in_Z);

fields = {
    res.Ts_C,    '固相催化剂温度 T_s (°C)';
    res.Tf_C,    '气相烧焦气温度 T_f (°C)';
    res.coke_wt, '催化剂积碳率 w_{coke} (wt%)';
    res.c_O2,    '氧气摩尔浓度 c_{O2} (mol/m^3)';
    res.p_Pa,    '床层表压分布 p (Pa)';
    res.uz_mms,  '固相下落速度 u_z (mm/s)'
};

fig = figure('Visible', 'off', 'Color', 'w', 'Position', [80, 60, 1500, 900]);
tlo = tiledlayout(fig, 2, 3, 'TileSpacing', 'compact', 'Padding', 'compact');
poly_r = [R_in_bot, R_out, R_out, R_in_top, R_in_bot];
poly_z = [0, 0, H_bed, H_bed, 0];

for k = 1:6
    val = fields{k, 1};
    ax = nexttile(tlo, k); hold(ax, 'on');
    F = scatteredInterpolant(res.r, res.z, val, 'linear', 'nearest');
    V = F(R, Z);
    surf(ax, R, Z, zeros(size(R)), V, 'EdgeColor', 'none', 'FaceColor', 'interp');
    view(ax, 2);
    if max(val) - min(val) > 1e-9
        contour(ax, R, Z, V, 8, 'LineColor', [0.15 0.15 0.15], 'LineWidth', 0.5);
    end
    plot(ax, poly_r, poly_z, 'k-', 'LineWidth', 1.5);
    title(ax, fields{k, 2}, 'FontSize', 11, 'FontWeight', 'bold');
    subtitle(ax, sprintf('Min: %.3g | Max: %.3g', min(val), max(val)), 'FontSize', 9);
    xlabel(ax, 'r (m)'); ylabel(ax, 'z (m)');
    xlim(ax, [R_in_bot-0.05, R_out+0.05]); ylim(ax, [-0.1, H_bed+0.1]);
    colormap(ax, 'turbo'); colorbar(ax); grid(ax, 'on'); box(ax, 'on');
end
exportgraphics(fig, outPngPath, 'Resolution', 200);
close(fig);
end
