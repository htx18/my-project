% =========================================================================
% Step 1: 工艺进料工况注入与自洽流场求解 (Step 1 Process Injection)
% 依据文档: model_semantic_dictionary.md (第四/五/六/七条)
% 输入资产: d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14.mph (原始母本)
% 留痕产物: step1_process_verified.mph, step1_log.txt
% =========================================================================

diary('d:\资料-重整\学习资料\重整再生器\tmp\step1_log.txt');
addpath('D:\COMSOL60\Multiphysics\mli');

try
    mphstart('localhost', 2036);
catch ME
    disp(['mphstart notice: ', ME.message]);
end

disp('=== [Step 1] Loading base model: Regenerator14.mph ===');
model = mphload('d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14.mph');

disp('=== [Step 1] Injecting Yunnan 2.4 Mt/a industrial DCS parameters ===');
% 1. 催化剂循环量: M_cat = 1100 kg/h
model.param.set('M_cat', '1100[kg/h]');

% 2. 一段进风预热温度: T_gas_in1 = 476.9 degC (1220TIC12041)
model.param.set('T_gas_in1', '476.9[degC]');

% 3. 一段进风氧含量: y_O2_in1 = 0.0067 (0.67% mol, 1220AIC12003)
model.param.set('y_O2_in1', '0.0067');

% 4. 待生催化剂落料温度: T_solid_in = 440 degC (~713 K)
model.param.set('T_solid_in', '440[degC]');

% 5. 待生催化剂初生炭含量: w_coke_in = 0.038 (3.8% wt)
model.param.set('w_coke_in', '0.038');

% 6. 再生系统操作背压: P_abs = 0.35 MPa (1220PI12027)
model.param.set('P_abs', '0.35[MPa]');

% 7. 标况主进气风量: Q_gas_std = 18000 m^3/h
model.param.set('Q_gas_std', '18000[m^3/h]');

% 阻尼与迭代步数微调(防止非线性初温跳变)
try
    model.sol('sol1').feature('s1').set('damp', 'constant');
    model.sol('sol1').feature('s1').set('dampconst', 0.5);
    model.sol('sol1').feature('s1').set('maxiter', 150);
catch ME
end

disp('=== [Step 1] Executing solver sol1 with real process conditions ===');
tic;
model.sol('sol1').runAll;
t_solve = toc;
fprintf('Solver completed successfully in %.2f seconds!\n', t_solve);

% 提取物理场自洽性检验
T_data = mpheval(model, 'T');
coke_data = mpheval(model, 'mass_frac_C');

num_pts = length(T_data.d1);
T_min = min(T_data.d1);
T_max = max(T_data.d1);
coke_min = min(coke_data.d1);
coke_max = max(coke_data.d1);

fprintf('VERIFICATION METRICS:\n');
fprintf('  - Solution Points: %d\n', num_pts);
fprintf('  - Temperature Range: %.2f K ~ %.2f K\n', T_min, T_max);
fprintf('  - Coke Fraction Range: %.4f ~ %.4f\n', coke_min, coke_max);

% 保存阶段性模型
target_mph = 'd:\资料-重整\学习资料\重整再生器\tmp\step1_process_verified.mph';
mphsave(model, target_mph);
fprintf('Saved Step 1 verified model to: %s\n', target_mph);

diary off;
exit;
