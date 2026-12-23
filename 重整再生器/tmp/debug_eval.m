addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end

m = mphload('d:\资料-重整\学习资料\重整再生器\tmp\step3_final_cone_verified.mph');
disp('=== Checking step3_final_cone_verified.mph ===');
info = mphsolinfo(m);
disp(info);
try
    dsets = m.result.dataset.tags;
    disp('Datasets:');
    for i = 1:length(dsets)
        disp(['  ', dsets{i}]);
    end
catch
end

try
    T1 = mpheval(m, 'T', 'dataset', 'dset1');
    disp(['T with dset1 points: ', num2str(length(T1.d1))]);
catch ME
    disp(['dset1 eval error: ', ME.message]);
end

try
    T_all = mpheval(m, 'T', 'selection', 1);
    disp(['T with selection 1 points: ', num2str(length(T_all.d1))]);
catch ME
    disp(['selection 1 eval error: ', ME.message]);
end

exit;
