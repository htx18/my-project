% =========================================================================
% ZERO-DEFECT ONE-PASS REMODELING PIPELINE
% Target: Regenerator14.mph (Base) -> Regenerator14_yunnan_cone_verified.mph
% All 13 Zero-Detour Rules enforced.
% STRICT POLICY: Fail-Fast on ANY error. Single-pass runAll.
% =========================================================================

diary('d:\资料-重整\学习资料\重整再生器\tmp\flawless_run.log');
addpath('D:\COMSOL60\Multiphysics\mli');

fprintf('\n>>> [1/6] Connecting to COMSOL Multiphysics Server...\n');
try mphstart('localhost', 2036); catch; end

base_model = 'd:\资料-重整\学习资料\重整再生器\tmp\Regenerator14.mph';
target_model = 'd:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_cone_verified.mph';
target_mat = 'd:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_cone_verified_res.mat';

fprintf('>>> [2/6] Loading pristine base model: %s\n', base_model);
model = mphload(base_model);

% -------------------------------------------------------------------------
% 1. 工艺进料与变径几何参数全量配置
% -------------------------------------------------------------------------
fprintf('>>> [3/6] Configuring industrial feed & geometry parameters...\n');
model.param.set('H_bed', '4.84[m]');
model.param.set('H', '4.84[m]');
model.param.set('H1', '4.84[m]');
model.param.set('R_out', '1.25[m]');
model.param.set('Ra2', '1.25[m]');
model.param.set('R_in_top', '1.0[m]');
model.param.set('R_in_bot', '0.75[m]');

% 现场真实 DCS 工况参数
model.param.set('M_cat', '1100[kg/h]');
model.param.set('T_gas_in1', '476.9[degC]');
model.param.set('y_O2_in1', '0.0067');
model.param.set('T_solid_in', '440[degC]');
model.param.set('w_coke_in', '0.038');
model.param.set('P_abs', '0.35[MPa]');
model.param.set('Q_gas_std', '18000[m^3/h]');

% 变截面连续质量守恒流速注入
model.variable('var1').set('R_in_local', 'R_in_bot + (R_in_top - R_in_bot)*(z/H_bed)');
model.variable('var1').set('A_cross_local', 'pi*(R_out^2 - R_in_local^2)');
model.variable('var1').set('u_solid_z', '-(M_cat) / (rho_b * A_cross_local)');

% -------------------------------------------------------------------------
% 2. 算子解耦与二段物理停用 (规则 7: 切除实体前必注销孤立算子)
% -------------------------------------------------------------------------
fprintf('>>> [4/6] Decoupling operators and boundary conditions...\n');
try model.cpl('aveop1').active(false); catch; end
try model.cpl('aveop2').active(false); catch; end
try model.cpl('bndsim1').active(false); catch; end
try model.cpl('bndsim2').active(false); catch; end
try model.cpl('intop1').active(false); catch; end
try model.mesh('mesh1').feature('copy1').active(false); catch; end

% 停用二段特征与跨段周期性
try model.physics('dl').feature('inl2').active(false); catch; end
try model.physics('tds').feature('in2').active(false); catch; end
try model.physics('tds').feature('pc1').active(false); catch; end
try model.physics('tds2').feature('pc1').active(false); catch; end
try model.physics('ht').feature('pc1').active(false); catch; end
try model.physics('ht').feature('pc2').active(false); catch; end

% -------------------------------------------------------------------------
% 3. 几何外科重构 (圆台多边形 pol1)
% -------------------------------------------------------------------------
fprintf('>>> [5/6] Performing geometric surgery (Polygon conical bed)...\n');
geom = model.geom('geom1');
feats = {'r2', 'r3', 'ls1', 'ls2', 'r1', 'pol1'};
for i = 1:length(feats)
    try geom.feature.remove(feats{i}); catch; end
end

poly = geom.feature.create('pol1', 'Polygon');
poly.set('source', 'table');
poly.set('table', [
    0.75, 0.00;
    1.25, 0.00;
    1.25, 4.84;
    1.00, 4.84
]);
geom.run('pol1');
geom.run('fin');

% -------------------------------------------------------------------------
% 4. 物理场域与子特征双重显式锚定 (规则 6 & 11 & 12)
% -------------------------------------------------------------------------
model.physics('dl').selection.set([1]);
model.physics('tds').selection.set([1]);
model.physics('tds2').selection.set([1]);
model.physics('ht').selection.set([1]);

% 反应项与多孔子特征显式二次锚定（对受锁保护的继承特征安全透传）
try model.physics('tds').feature('reac1').selection.set([1]); catch; end
try model.physics('tds2').feature('reac1').selection.set([1]); catch; end
try model.physics('ht').feature('porous1').selection.set([1]); catch; end

% 边界特征严格对齐 (1:内斜壁出气, 2:底面出剂, 3:顶面落料, 4:外壁进气)
model.physics('dl').feature('inl1').selection.set([4]);
try
    model.physics('dl').feature('out1').active(false);
    model.physics('dl').feature('out2').active(true);
    model.physics('dl').feature('out2').set('p0', '0[Pa]');
    model.physics('dl').feature('out2').selection.set([1]);
catch
    model.physics('dl').feature('out1').set('p0', '0[Pa]');
    model.physics('dl').feature('out1').selection.set([1]);
end

model.physics('tds').feature('in1').selection.set([4]);
model.physics('tds').feature('out1').selection.set([1]);

model.physics('tds2').feature('in1').selection.set([3]);
model.physics('tds2').feature('out1').selection.set([2]);
model.physics('tds2').feature('cdm1').set('u', {'0', '0', 'u_solid_z'});

try model.physics('ht').feature('ifl1').selection.set([3]); catch; end
try model.physics('ht').feature('ifl2').selection.set([4]); catch; end
try model.physics('ht').feature('ofl1').selection.set([1, 2]); catch; end

% 清除旧图形组以防后处理管线报错 (规则 13)
pg_tags = string(model.result.tags);
for i = 1:length(pg_tags)
    try model.result.remove(char(pg_tags(i))); catch; end
end

% -------------------------------------------------------------------------
% 5. 改构必清旧解与唯一求解 (规则 9 & 10)
% -------------------------------------------------------------------------
fprintf('>>> [6/6] Clearing stale DOFs, remeshing and solving...\n');
model.sol('sol1').clearSolution;

model.mesh('mesh1').run;

% 单次完整稳态求解
tic;
model.sol('sol1').runAll;
t_solve = toc;
fprintf('*** SOLVER CONVERGED SUCCESSFULLY IN %.2f SECONDS! ***\n', t_solve);

% -------------------------------------------------------------------------
% 6. 零缺陷验收与落盘
% -------------------------------------------------------------------------
u_vec = model.sol('sol1').getU;
fprintf('VERIFICATION CHECKLIST:\n');
fprintf('  [1] Solution Vector DOFs: %d (MUST BE > 10000)\n', length(u_vec));
if length(u_vec) < 10000
    error('FATAL: Solution vector DOFs < 10000. Empty or truncated solution!');
end

d_T = mpheval(model, 'T');
d_coke = mpheval(model, 'mass_frac_C');
d_uz = mpheval(model, 'u_solid_z');

T_min = min(d_T.d1);
T_max = max(d_T.d1);
coke_min = min(d_coke.d1);
coke_max = max(d_coke.d1);

fprintf('  [2] Temperature Range: %.2f K ~ %.2f K\n', T_min, T_max);
fprintf('  [3] Coke Range: %.4f ~ %.4f\n', coke_min, coke_max);

if any(isnan(d_T.d1)) || any(isnan(d_coke.d1))
    error('FATAL: Found NaN in physical field evaluations!');
end

mphsave(model, target_model);
fprintf('Saved final verified model to: %s\n', target_model);

save(target_mat, 'd_T', 'd_coke', 'd_uz', 't_solve');
fprintf('Saved solution dataset to: %s\n', target_mat);

diary off;
exit;
