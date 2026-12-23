% =========================================================================
% 严格基于历史最终生效文件链，从原始母本从零构建单矩形副本并做一致性比对
% 输入: d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14.mph (原始齐鲁母本)
% 目标产物: d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_single_rectangle_rebuilt.mph
% 比对基准: d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_single_rectangle.mph
% =========================================================================

diary('d:\资料-重整\学习资料\重整再生器\tmp\rebuild_and_diff_log.txt');
addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end

disp('======================================================================');
disp('>>> [Phase 1] 运行 yunnan_fix_run 逻辑: 几何尺寸放大与流速跟随');
disp('======================================================================');
model = mphload('d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14.mph');

model.param.set('H_bed', '4.84[m]');
model.param.set('H', '4.84[m]');
model.param.set('H1', '4.84[m]');
model.param.set('R_in', '1.0[m]');
model.param.set('Ra1', '1.0[m]');
model.param.set('R_out', '1.25[m]');
model.param.set('Ra2', '1.25[m]');
model.param.set('Ra3', '1.375[m]');
model.param.set('Q_gas_std', '7769[m^3/h]*(4.84/1.41)');

model.geom('geom1').feature('r1').set('size', {'Ra2-Ra1', 'H1'});
model.geom('geom1').feature('r1').set('pos', {'Ra1', '0'});
model.geom('geom1').feature('r2').set('size', {'Ra2-Ra1', 'H1'});
model.geom('geom1').feature('r2').set('pos', {'Ra1', '-0.8-H1'});
model.geom('geom1').feature('r3').set('size', {'Ra3', 'H1*2+0.8'});
model.geom('geom1').feature('r3').set('pos', {'0', '-0.8-H1'});
model.geom('geom1').run;

try
    model.sol('sol1').feature('s1').set('damp', 'constant');
    model.sol('sol1').feature('s1').set('dampconst', 0.5);
    model.sol('sol1').feature('s1').set('maxiter', 150);
catch ME
    disp(['Solver setting note: ', ME.message]);
end

model.mesh('mesh1').run;
model.sol('sol1').runAll;
disp('Phase 1 converged!');

disp('======================================================================');
disp('>>> [Phase 2] 运行 run_yunnan_process 逻辑: 注入云南 DCS 真实工况');
disp('======================================================================');
model.param.set('M_cat', '1100[kg/h]');
model.param.set('T_gas_in1', '476.9[degC]');
model.param.set('y_O2_in1', '0.0067');
model.param.set('T_solid_in', '440[degC]');
model.param.set('w_coke_in', '0.038');
model.param.set('P_abs', '0.35[MPa]');
model.param.set('Q_gas_std', '18000[m^3/h]');

model.sol('sol1').runAll;
disp('Phase 2 converged!');

disp('======================================================================');
disp('>>> [Phase 3] 运行解耦与单段收缩: 注销算子并同步收缩物理场至 Domain 4');
disp('======================================================================');
% SKILL 踩坑总结第四条: "停用进料后必须同步将物理场作用域收缩至 Domain 4，防止二段变为无源死域引发 NaN/Inf 残差"
model.physics('dl').feature('out2').set('p0', '0[Pa]');
try model.physics('dl').feature('inl2').active(false); catch; end
try model.physics('tds').feature('in2').active(false); catch; end
try model.physics('tds').feature('pc1').active(false); catch; end
try model.physics('tds2').feature('pc1').active(false); catch; end
try model.physics('ht').feature('pc1').active(false); catch; end
try model.physics('ht').feature('pc2').active(false); catch; end
try model.cpl('bndsim1').active(false); catch; end
try model.cpl('bndsim2').active(false); catch; end
try model.mesh('mesh1').feature('copy1').active(false); catch; end

% 同步收缩至 Domain 4
model.physics('dl').selection.set([4]);
model.physics('tds').selection.set([4]);
model.physics('tds2').selection.set([4]);
model.physics('ht').selection.set([4]);
model.physics('tds2').feature('out1').selection.set([10]);

model.sol('sol1').feature('s1').feature('se1').set('maxsegiter', 200);
model.sol('sol1').feature('s1').feature('se1').feature('ssDef').set('subdamp', 0.8);

model.mesh('mesh1').run;
model.sol('sol1').runAll;
disp('Phase 3 (Decoupled & Domain 4 converged)!');

disp('======================================================================');
disp('>>> [Phase 5] 运行 clean_single_rectangle & fix_cpl: 切除多余实体与注销孤立算子');
disp('======================================================================');
% 必须在删除几何前或求解前，注销源边界被删除的 aveop1/aveop2
try model.cpl('aveop1').active(false); catch; end
try model.cpl('aveop2').active(false); catch; end
try model.cpl('intop1').active(false); catch; end

model.geom('geom1').feature.remove('r2');
model.geom('geom1').feature.remove('r3');
model.geom('geom1').feature.remove('ls1');
model.geom('geom1').feature.remove('ls2');
model.geom('geom1').run;

model.physics('dl').selection.set([1]);
model.physics('tds').selection.set([1]);
model.physics('tds2').selection.set([1]);
model.physics('ht').selection.set([1]);

model.physics('dl').feature('inl1').selection.set([4]);
model.physics('dl').feature('out2').selection.set([1]);
try model.physics('dl').feature('out1').active(false); catch; end

model.physics('tds').feature('in1').selection.set([4]);
model.physics('tds').feature('out1').selection.set([1]);

model.physics('tds2').feature('in1').selection.set([3]);
model.physics('tds2').feature('out1').selection.set([2]);

try model.physics('ht').feature('ifl1').selection.set([3]); catch; end
try model.physics('ht').feature('ifl2').selection.set([4]); catch; end
try model.physics('ht').feature('ofl1').selection.set([1, 2]); catch; end

model.mesh('mesh1').run;
model.sol('sol1').runAll;
disp('Phase 5 converged!');

target_rebuilt = 'd:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_single_rectangle_rebuilt.mph';
mphsave(model, target_rebuilt);
fprintf('Rebuilt single rectangle model saved to: %s\n', target_rebuilt);

disp('======================================================================');
disp('>>> [Phase 6] 严格一致性比对: 重构副本 vs 上周历史单矩形基准');
disp('======================================================================');
ref_model = mphload('d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_single_rectangle.mph');

% 1. 自由度与解集点数比对
T_new = mpheval(model, 'T');
T_ref = mpheval(ref_model, 'T');

coke_new = mpheval(model, 'mass_frac_C');
coke_ref = mpheval(ref_model, 'mass_frac_C');

diff_report = 'd:\资料-重整\学习资料\重整再生器\tmp\single_rect_consistency_report.txt';
fid = fopen(diff_report, 'w', 'n', 'UTF-8');
fprintf(fid, '=== 单矩形从零重构副本 vs 上周基准一致性验证报告 ===\n');
fprintf(fid, '重构模型: %s\n', target_rebuilt);
fprintf(fid, '基准模型: d:\\资料-重整\\学习资料\\重整再生器\\tmp\\Regenerator14_yunnan_single_rectangle.mph\n\n');

fprintf(fid, '1. 求解数据规模对比:\n');
fprintf(fid, '   - 解向量点数 (Points): 重构副本 = %d, 基准模型 = %d (差异: %d)\n', length(T_new.d1), length(T_ref.d1), length(T_new.d1) - length(T_ref.d1));

fprintf(fid, '2. 温度场极值对比:\n');
fprintf(fid, '   - 重构副本 Tmin=%.4f K, Tmax=%.4f K\n', min(T_new.d1), max(T_new.d1));
fprintf(fid, '   - 基准模型 Tmin=%.4f K, Tmax=%.4f K\n', min(T_ref.d1), max(T_ref.d1));
fprintf(fid, '   - 极值相对偏差: Delta_Tmax = %.4e K\n', abs(max(T_new.d1) - max(T_ref.d1)));

fprintf(fid, '3. 残碳场极值对比:\n');
fprintf(fid, '   - 重构副本 cokemin=%.6f, cokemax=%.6f\n', min(coke_new.d1), max(coke_new.d1));
fprintf(fid, '   - 基准模型 cokemin=%.6f, cokemax=%.6f\n', min(coke_ref.d1), max(coke_ref.d1));
fprintf(fid, '   - 极值相对偏差: Delta_cokemax = %.4e\n', abs(max(coke_new.d1) - max(coke_ref.d1)));

% 4. 几何与网格单元对比
fprintf(fid, '4. 几何域与边界总数:\n');
fprintf(fid, '   - 重构副本: Domains=%d, Boundaries=%d\n', model.geom('geom1').getNDomains, model.geom('geom1').getNBoundaries);
fprintf(fid, '   - 基准模型: Domains=%d, Boundaries=%d\n', ref_model.geom('geom1').getNDomains, ref_model.geom('geom1').getNBoundaries);

fclose(fid);
fprintf('Consistency check completed! Report written to: %s\n', diff_report);

diary off;
exit;
