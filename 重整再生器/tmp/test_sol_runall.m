addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end

m = mphload('d:\资料-重整\学习资料\重整再生器\tmp\step3_final_cone_verified.mph');
disp('=== Study std1 in step3_final_cone_verified.mph ===');
st = string(m.study('std1').feature.tags);
for i = 1:length(st)
    disp(['  Study feature: ', char(st(i))]);
end

disp('=== Sol1 features ===');
sf = string(m.sol('sol1').feature.tags);
for i = 1:length(sf)
    disp(['  Sol feature: ', char(sf(i))]);
end

disp('=== Test model.sol(''sol1'').runAll ===');
try
    m.sol('sol1').runAll;
    T = mpheval(m, 'T');
    disp(['SUCCESS with sol1.runAll! Points = ', num2str(length(T.d1))]);
catch ME
    disp(['sol1.runAll error: ', ME.message]);
end

exit;
