addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end

m = mphload('d:\资料-重整\学习资料\重整再生器\tmp\step2_decoupled_verified.mph');
disp('=== Step 2 model solution test ===');
try
    m.mesh('mesh1').run;
    m.sol('sol1').runAll;
    T = mpheval(m, 'T', 'selection', 4);
    disp(['Step 2 T points = ', num2str(length(T.d1)), ', Tmax = ', num2str(max(T.d1))]);
catch ME
    disp(['Step 2 error: ', ME.message]);
end

exit;
