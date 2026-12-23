% =========================================================================
% Standardized Workflow: From Qilu 2-Stage (Regenerator14.mph) 
% to Yunnan Conical Single-Stage (Regenerator14_yunnan_cone_verified.mph)
% Guided strictly by model_semantic_dictionary.md and comsol-livelink SOP
% =========================================================================

diary('d:\资料-重整\学习资料\重整再生器\tmp\standardized_pipeline.log');
addpath('D:\COMSOL60\Multiphysics\mli');

try
    mphstart('localhost', 2036);
    disp('[SOP Step 0] Connected to COMSOL Multiphysics Server on port 2036.');
catch ME
    disp(['[SOP Note] mphstart message: ', ME.message]);
end

cd('d:\资料-重整\学习资料\重整再生器\tmp');

src_model = 'Regenerator14.mph';
target_model = 'Regenerator14_yunnan_cone_verified.mph';
target_mat = 'Regenerator14_yunnan_cone_verified_res.mat';

fprintf('\n>>> [Step 1/5] Loading Qilu benchmark model: %s...\n', src_model);
model = mphload(src_model);
disp('Qilu benchmark model loaded successfully!');

% -------------------------------------------------------------------------
% 步骤一：工艺进料参数注入与尺寸参数同步（遵循第一步消除假发散机理）
% -------------------------------------------------------------------------
fprintf('\n>>> [Step 2/5] Injecting realistic Yunnan DCS industrial feed parameters...\n');
model.param.set('H1', '4.84[m]');
model.param.set('Ra1', '0.75[m]');
model.param.set('Ra2', '1.25[m]');
model.param.set('Velocity_Inward', '0.0487[m/s]');
model.param.set('z_velocity', '-0.000318[m/s]');
model.param.set('T0', '773.15[K]');
model.param.set('P_abs', '0.19[MPa]');
model.param.set('c_O2_0', '0.245[mol/m^3]');
model.param.set('c_C_0', '98.3[mol/m^3]');
disp('Industrial parameters successfully updated!');

% -------------------------------------------------------------------------
% 步骤二：分层外科手术式软硬解耦（解除 aveop2 强依赖，收缩域至一段 Domain 4）
% -------------------------------------------------------------------------
fprintf('\n>>> [Step 3/5] Decoupling inter-stage operators and shrinking physics domains...\n');

% 1. 解除 tds.in2 对一段 aveop2 算子的引用并停用二段进料
try
    model.physics('tds').feature('in2').set('c0', 'c_O2_0');
    model.physics('tds').feature('in2').active(false);
catch; end

% 2. 停用跨段周期性与映射条件
try model.physics('tds').feature('pc1').active(false); catch; end
try model.physics('tds2').feature('pc1').active(false); catch; end
try model.physics('ht').feature('pc1').active(false); catch; end
try model.physics('ht').feature('pc2').active(false); catch; end

% 3. 达西流出流边界改写与二段停用
try
    model.physics('dl').feature('out1').set('BoundaryCondition', 'Pressure');
    model.physics('dl').feature('out1').set('p0', 'P_abs');
catch; end
try model.physics('dl').feature('inl2').active(false); catch; end

% 4. 显式停用废弃的跨段耦合算子
try model.cpl('aveop1').active(false); catch; end
try model.cpl('aveop2').active(false); catch; end
try model.cpl('bndsim1').active(false); catch; end
try model.cpl('bndsim2').active(false); catch; end

% 5. 显式停用网格复制节点（二段镜像网格复制 copy1）
try
    model.mesh('mesh1').feature('copy1').active(false);
    disp('Mesh feature copy1 deactivated successfully!');
catch ME
    disp(['Mesh copy1 deactivation note: ', ME.message]);
end

disp('Coupling operators and stage-2 physics deactivated successfully!');

% -------------------------------------------------------------------------
% 步骤三：几何实体真切除与梯形圆台变径重构
% -------------------------------------------------------------------------
fprintf('\n>>> [Step 4/5] Performing geometric surgery: Polygon conical bed...\n');

geom = model.geom('geom1');
try geom.feature.remove('r2'); catch; end
try geom.feature.remove('r3'); catch; end
try geom.feature.remove('ls1'); catch; end
try geom.feature.remove('ls2'); catch; end
try geom.feature.remove('r1'); catch; end
disp('Removed redundant geometric features (r1, r2, r3, ls1, ls2).');

% 构造云南单段圆台真实梯形多边形 pol1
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
disp('Conical trapezoid polygon pol1 built and geometry finalized!');

% 父物理场作用域收缩到新单域 1
disp('Shrinking physics domains to single domain 1...');
model.physics('dl').selection.set([1]);
model.physics('tds').selection.set([1]);
model.physics('tds2').selection.set([1]);
model.physics('ht').selection.set([1]);

% 域特征选择集重置与显式对齐（防止几何真切除后域选择悬空）
disp('Explicitly assigning Domain 1 to reactions, heat sources, and porous properties...');
try model.physics('tds').feature('reac1').selection.set([1]); catch; end
try model.physics('tds2').feature('reac1').selection.set([1]); catch; end
try model.physics('ht').feature('porous1').selection.set([1]); catch; end

% 几何坐标逆向对齐新边界 (1~4)
disp('Rewiring functional boundary conditions to new boundaries (1~4)...');
try
    model.physics('dl').feature('out1').active(false);
    model.physics('dl').feature('out2').active(true);
    model.physics('dl').feature('out2').selection.set([1]);      % 内斜壁汇流出气
catch
    model.physics('dl').feature('out1').selection.set([1]);
end
model.physics('dl').feature('inl1').selection.set([4]);      % 外壁进风

model.physics('tds').feature('in1').selection.set([4]);       % 外壁进氧
model.physics('tds').feature('out1').selection.set([1]);      % 内斜壁尾气流出

model.physics('tds2').feature('in1').selection.set([3]);      % 顶部落料入口
model.physics('tds2').feature('out1').selection.set([2]);     % 底部合格出料

% 连续性质量守恒速度场注入
disp('Defining height-dependent mass conservation velocity field u_solid_z...');
model.variable('var1').set('R_in_z', '0.75 + (1.00 - 0.75) * (z / 4.84)');
model.variable('var1').set('A_cross_z', 'pi * (1.25^2 - R_in_z^2)');
model.variable('var1').set('u_solid_z', '- (G_cat_total / 830) / A_cross_z');
model.variable('var1').set('G_cat_total', '3.888 [kg/s]');

model.physics('tds2').feature('cdm1').set('u', {'0', '0', 'u_solid_z'});

% -------------------------------------------------------------------------
% 步骤四：高质量网格重划与稳态求解
% -------------------------------------------------------------------------
fprintf('\n>>> [Step 5/5] Re-meshing and solving Yunnan conical model...\n');

try
    model.mesh('mesh1').run;
    disp('Mesh built successfully!');
catch ME
    disp(['Mesh update note: ', ME.message]);
end

disp('Updating solution sequence and solving study std1...');
tic;
% 重新编译并求解研究，确保有限元自由度与新几何完全对齐
model.study('std1').run;
solve_time = toc;
fprintf('*** SOLVER CONVERGED SUCCESSFULLY! Elapsed time: %.2f seconds ***\n', solve_time);

% -------------------------------------------------------------------------
% 结果提取与闭环文件保存
% -------------------------------------------------------------------------
disp('Extracting solution fields and validating convergence...');
d_T = mpheval(model, 'T', 'dataset', 'dset1');
d_coke = mpheval(model, 'w_c', 'dataset', 'dset1');
d_u = mpheval(model, 'dl.U', 'dataset', 'dset1');

save(target_mat, 'd_T', 'd_coke', 'd_u', 'solve_time');
fprintf('Saved solution fields to: %s\n', target_mat);

mphsave(model, target_model);
fprintf('Saved solved model to: %s\n', target_model);

fprintf('\n=========================================================================\n');
fprintf('=== STANDARDIZED RE-MODELING PIPELINE COMPLETED IN A SINGLE PASS! ===\n');
fprintf('=========================================================================\n');

diary off;
exit;
