addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end

m = mphload('d:\资料-重整\学习资料\重整再生器\tmp\step3_final_cone_verified.mph');
disp('=== Study std1 in step3_final_cone_verified.mph ===');
st = m.study('std1').feature.tags;
for i = 1:length(st)
    disp(['  Study feature: ', st{i}]);
end

disp('=== Sol1 features ===');
sf = m.sol('sol1').feature.tags;
for i = 1:length(sf)
    disp(['  Sol feature: ', sf{i}]);
end

disp('=== Variables under v1 ===');
try
    vf = m.sol('sol1').feature('v1').feature.tags;
    for i = 1:length(vf)
        disp(['    v1 subfeature: ', vf{i}]);
    end
catch ME
    disp(['v1 read error: ', ME.message]);
end

exit;
