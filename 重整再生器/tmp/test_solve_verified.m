addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end
disp('Testing model.sol(sol1).runAll on verified model...');
model = mphload('d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_cone_verified.mph');
try
    model.sol('sol1').runAll;
    disp('sol1.runAll succeeded without error!');
catch ME
    disp(['sol1.runAll error: ', ME.message]);
end
try
    model.study('std1').run;
    disp('study(std1).run succeeded without error!');
catch ME
    disp(['study(std1).run error: ', ME.message]);
end
exit;