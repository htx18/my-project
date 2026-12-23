addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end

m = mphload('d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_single_rectangle_rebuilt.mph');
disp('=== Rebuilt Model Sol Structure ===');
u = m.sol('sol1').getU;
disp(['Raw solution vector length: ', num2str(length(u))]);
disp(['Norm of solution vector: ', num2str(norm(u))]);
disp(['U min: ', num2str(min(u)), ', U max: ', num2str(max(u))]);

exit;
