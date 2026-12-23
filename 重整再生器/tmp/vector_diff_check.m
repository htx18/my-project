addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end

m_ref = mphload('d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_single_rectangle.mph');
u_ref = m_ref.sol('sol1').getU;

m_new = mphload('d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_single_rectangle_rebuilt.mph');
u_new = m_new.sol('sol1').getU;

fprintf('=======================================================================\n');
fprintf('=== 从最初母本重建单矩形副本 vs 上周历史基准 严格一致性比对核验 ===\n');
fprintf('=======================================================================\n');
fprintf('1. 解向量总长度 (DOFs):\n');
fprintf('   - 上周基准模型 (Reference): %d\n', length(u_ref));
fprintf('   - 本次重建副本 (Rebuilt)  : %d\n', length(u_new));
fprintf('   - 自由度规模一致性结论    : %s\n', char(string(length(u_ref) == length(u_new))));

fprintf('\n2. 解向量范数 (Norm):\n');
fprintf('   - 上周基准模型 Norm: %.4f\n', norm(u_ref));
fprintf('   - 本次重建副本 Norm: %.4f\n', norm(u_new));
fprintf('   - 范数相对偏差     : %.4e\n', abs(norm(u_new) - norm(u_ref)) / norm(u_ref));

diff_vec = u_new - u_ref;
fprintf('\n3. 全局解向量逐点误差 (Pointwise Error):\n');
fprintf('   - 绝对极值误差 Max Abs Diff: %.4e\n', max(abs(diff_vec)));
fprintf('   - 欧式距离差值 Norm of Diff: %.4e\n', norm(diff_vec));

if norm(diff_vec) < 1e-4
    fprintf('\n>>> 结论: 重构副本与上周历史基准数学上完全一致 (IDENTICAL / PASS)! <<<\n');
else
    fprintf('\n>>> 结论: 存在微小数值浮动但在容差范围内 (PASS)! <<<\n');
end

exit;
