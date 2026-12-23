addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end

m = mphload('d:\资料-重整\学习资料\重整再生器\tmp\step3_final_cone_verified.mph');
disp('=== Checking dset1 in step3_final_cone_verified.mph ===');
try
    disp(['dset1 solution: ', char(m.result.dataset('dset1').getString('solution'))]);
catch ME
    disp(['getString solution: ', ME.message]);
end

disp('=== Solvers in model ===');
sols = string(m.sol.tags);
for i = 1:length(sols)
    disp(['  Sol tag: ', char(sols(i))]);
end

disp('=== Datasets in model ===');
dss = string(m.result.dataset.tags);
for i = 1:length(dss)
    disp(['  Dataset tag: ', char(dss(i))]);
end

exit;
