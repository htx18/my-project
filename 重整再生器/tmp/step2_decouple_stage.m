% =========================================================================
% Step 2: 结构拓扑外科解耦 (Step 2 Topological Decoupling to Single Stage)
% 依据文档: model_semantic_dictionary.md (第二/三/四/六条)
% 输入资产: d:\资料-重整\学习资料\重整再生器\tmp\step1_process_verified.mph
% 留痕产物: step2_decoupled_verified.mph, step2_log.txt
% =========================================================================

diary('d:\资料-重整\学习资料\重整再生器\tmp\step2_log.txt');
addpath('D:\COMSOL60\Multiphysics\mli');

try
    mphstart('localhost', 2036);
catch ME
    disp(['mphstart notice: ', ME.message]);
end

disp('=== [Step 2] Loading Step 1 model: step1_process_verified.mph ===');
model = mphload('d:\资料-重整\学习资料\重整再生器\tmp\step1_process_verified.mph');

disp('=== [Step 2.1] Decoupling boundary conditions and deactivating stage-2 features ===');
% 1. 达西流动 dl: 一段出气边界改写为独立出流压力 (p0 = 0 Pa / P_abs)
try
    model.physics('dl').feature('out2').set('p0', '0[Pa]');
catch ME
    disp(['dl.out2 note: ', ME.message]);
end
try model.physics('dl').feature('inl2').active(false); catch; end

% 2. 气相传递 tds: 停用二段补氧进料与段间周期性
try model.physics('tds').feature('in2').active(false); catch; end
try model.physics('tds').feature('pc1').active(false); catch; end

% 3. 固相传递 tds2: 停用跨段周期性
try model.physics('tds2').feature('pc1').active(false); catch; end

% 4. 传热 ht: 停用跨段周期性热边界
try model.physics('ht').feature('pc1').active(false); catch; end
try model.physics('ht').feature('pc2').active(false); catch; end

% 5. 跨段算子与网格镜像注销
try model.cpl('bndsim1').active(false); catch; end
try model.cpl('bndsim2').active(false); catch; end
try model.mesh('mesh1').feature('copy1').active(false); catch; end

disp('=== [Step 2.2] Shrinking physics domain selections to Domain 4 strictly ===');
% 将四大物理场作用域统一收缩到一段主床层 Domain 4，剔除二段无源死域
model.physics('dl').selection.set([4]);
model.physics('tds').selection.set([4]);
model.physics('tds2').selection.set([4]);
model.physics('ht').selection.set([4]);

% 固相出口锁定为一段底面出料边界 (Boundary 10)
try model.physics('tds2').feature('out1').selection.set([10]); catch; end

% 网格重构与分离求解器稳定阻尼配置
disp('=== [Step 2.3] Re-running mesh and executing solver sol1 ===');
try
    model.sol('sol1').feature('s1').feature('se1').set('maxsegiter', 200);
    model.sol('sol1').feature('s1').feature('se1').feature('ssDef').set('subdamp', 0.8);
catch ME
end

try
    model.mesh('mesh1').run;
    disp('Mesh updated successfully for pure Domain 4!');
catch ME
    disp(['Mesh notice: ', ME.message]);
end

tic;
model.sol('sol1').runAll;
t_solve = toc;
fprintf('Step 2 decoupled solver completed successfully in %.2f seconds!\n', t_solve);

% 提取单段纯净解
T_data = mpheval(model, 'T', 'selection', 4);
coke_data = mpheval(model, 'mass_frac_C', 'selection', 4);

num_pts = length(T_data.d1);
T_min = min(T_data.d1);
T_max = max(T_data.d1);
coke_min = min(coke_data.d1);
coke_max = max(coke_data.d1);

fprintf('STEP 2 VERIFICATION METRICS:\n');
fprintf('  - Solution Points on Domain 4: %d\n', num_pts);
fprintf('  - Temperature Range: %.2f K ~ %.2f K\n', T_min, T_max);
fprintf('  - Coke Fraction Range: %.4f ~ %.4f\n', coke_min, coke_max);

% 保存阶段性模型
target_mph = 'd:\资料-重整\学习资料\重整再生器\tmp\step2_decoupled_verified.mph';
mphsave(model, target_mph);
fprintf('Saved Step 2 decoupled model to: %s\n', target_mph);

diary off;
exit;
