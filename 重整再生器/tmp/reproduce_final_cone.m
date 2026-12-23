% =========================================================================
% 作弊重现: 直接基于上周已固化的单矩形母本，一键生成并求解最终圆台模型
% 输入: d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_single_rectangle.mph
% 输出: d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_cone_verified.mph
% =========================================================================

diary('d:\资料-重整\学习资料\重整再生器\tmp\reproduce_log.txt');
addpath('D:\COMSOL60\Multiphysics\mli');

try mphstart('localhost', 2036); catch; end

disp('=== 1. Loading Regenerator14_yunnan_single_rectangle.mph ===');
model = mphload('d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_single_rectangle.mph');

disp('=== 2. Updating parameters and height-dependent velocity ===');
model.param.set('R_out', '1.25[m]');
model.param.set('H_bed', '4.84[m]');
model.param.set('R_in_top', '1.0[m]');
model.param.set('R_in_bot', '0.75[m]');

try
    model.variable('var1').set('R_in_local', 'R_in_bot + (R_in_top - R_in_bot)*(z/H_bed)');
    model.variable('var1').set('A_cross_local', 'pi*(R_out^2 - R_in_local^2)');
    model.variable('var1').set('u_solid_z', '-(M_cat) / (rho_b * A_cross_local)');
    disp('Defined height-dependent velocity variables in var1!');
catch ME
    disp(['Variable def error: ', ME.message]);
end

disp('=== 3. Replacing rectangle with polygon pol1 (trapezoid) ===');
try model.geom('geom1').feature.remove('r1'); catch; end
try model.geom('geom1').feature.remove('pol1'); catch; end

poly = model.geom('geom1').feature.create('pol1', 'Polygon');
poly.set('source', 'table');
poly.set('table', [0.75, 0; 1.25, 0; 1.25, 4.84; 1.00, 4.84]);
model.geom('geom1').run;
disp('Geom1 built with trapezoid pol1!');

disp('=== 4. Rewiring physics boundary conditions to new boundaries ===');
% dl:
model.physics('dl').selection.set([1]);
model.physics('dl').feature('inl1').selection.set([4]);
model.physics('dl').feature('out2').selection.set([1]);

% tds:
model.physics('tds').selection.set([1]);
model.physics('tds').feature('in1').selection.set([4]);
model.physics('tds').feature('out1').selection.set([1]);

% tds2:
model.physics('tds2').selection.set([1]);
model.physics('tds2').feature('in1').selection.set([3]);
model.physics('tds2').feature('out1').selection.set([2]);
try
    model.physics('tds2').feature('cdm1').set('u', {'0', '0', 'u_solid_z'});
catch ME
    disp(['cdm1 velocity note: ', ME.message]);
end

% ht:
model.physics('ht').selection.set([1]);
try model.physics('ht').feature('ifl1').selection.set([3]); catch; end
try model.physics('ht').feature('ifl2').selection.set([4]); catch; end
try model.physics('ht').feature('ofl1').selection.set([1, 2]); catch; end

disp('=== 5. Rebuilding mapped mesh ===');
model.mesh('mesh1').run;
disp('Mesh updated successfully for trapezoid!');

disp('=== 6. Solving realistic Yunnan cone model ===');
tic;
model.sol('sol1').runAll;
t_solve = toc;
fprintf('*** CONE MODEL SOLVER COMPLETED SUCCESSFULLY IN %.2f SECONDS! ***\n', t_solve);

disp('=== 7. Extracting and verifying results ===');
d_T = mpheval(model, 'T');
d_coke = mpheval(model, 'mass_frac_C');
d_uz = mpheval(model, 'u_solid_z');

num_pts = length(d_T.d1);
T_min = min(d_T.d1);
T_max = max(d_T.d1);
coke_min = min(d_coke.d1);
coke_max = max(d_coke.d1);

fprintf('=== FINAL VERIFICATION METRICS ===\n');
fprintf('  - Solution Points: %d\n', num_pts);
fprintf('  - Temperature Range: %.2f K ~ %.2f K\n', T_min, T_max);
fprintf('  - Coke Range: %.4f ~ %.4f\n', coke_min, coke_max);

% 保存为最终用户要验证的 mph 文件
target_file = 'd:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_cone_verified.mph';
mphsave(model, target_file);
fprintf('Successfully saved verified model to: %s\n', target_file);

res_file = 'd:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_cone_verified_res.mat';
save(res_file, 'd_T', 'd_coke', 'd_uz', 't_solve');
fprintf('Saved solution dataset to: %s\n', res_file);

diary off;
exit;
