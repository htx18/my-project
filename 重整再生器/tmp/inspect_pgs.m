addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end

m = mphload('d:\资料-重整\学习资料\重整再生器\tmp\step3_final_cone_verified.mph');
disp('=== Checking PlotGroups in step3_final_cone_verified.mph ===');
pgs = string(m.result.tags);
disp(['Total Result PlotGroups: ', num2str(length(pgs))]);
for i = 1:length(pgs)
    disp(['  PlotGroup: ', char(pgs(i))]);
end

disp('=== Sol1 stationary solver status ===');
s1 = m.sol('sol1').feature('s1');
disp(['s1 active: ', num2str(s1.isActive)]);

% 运行并在 MATLAB 端捕获解算日志
disp('=== Running sol1 with solver log enabled ===');
try
    m.sol('sol1').runAll;
    info = mphsolinfo(m);
    disp(['Sol info size: ', num2str(info.size)]);
catch ME
    disp(['Run error: ', ME.message]);
end

exit;
