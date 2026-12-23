addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end
cd('d:\资料-重整\学习资料\重整再生器\tmp');
disp('Loading Regenerator14_yunnan_cone_verified.mph...');
model = mphload('Regenerator14_yunnan_cone_verified.mph');

disp('1. Re-attaching study to sol1 and updating solution variables...');
% When geometry is deleted, sol1's compiled variables (v1) still point to the old deleted geometry IDs!
% We must call study.createSolution or update the solver sequence!
model.study('std1').run;
disp('Study std1 run completed!');

disp('2. Evaluating solution fields to verify non-empty results...');
t = mpheval(model, 'T');
disp(['Evaluated T size: ', num2str(size(t.d1))]);
disp(['T min: ', num2str(min(t.d1)), ' T max: ', num2str(max(t.d1))]);

coke = mpheval(model, 'w_c');
disp(['Evaluated coke size: ', num2str(size(coke.d1))]);
disp(['Coke min: ', num2str(min(coke.d1)), ' Coke max: ', num2str(max(coke.d1))]);

disp('3. Saving verified model with fresh GUI solution data...');
mphsave(model, 'Regenerator14_yunnan_cone_verified.mph');
disp('Model saved successfully with solution data!');
exit;