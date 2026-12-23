addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end
model = mphload('d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_cone_verified.mph');
disp('=== Checking Plot Group 1 (pg1) expression and status ===');
try
    pg1 = model.result('pg1');
    surf1 = pg1.feature('surf1');
    expr = char(surf1.getString('expr'));
    disp(['pg1/surf1 expression: ', expr]);
    disp(['pg1/surf1 dataset: ', char(surf1.getString('data'))]);
catch ME
    disp(['pg1 check error: ', ME.message]);
end

disp('=== Evaluating T and w_c with empty dataset argument ===');
try
    t1 = mpheval(model, 'T');
    disp(['mpheval(model, T) size: ', num2str(size(t1.d1))]);
    if ~isempty(t1.d1)
        disp(['T range: ', num2str(min(t1.d1)), ' to ', num2str(max(t1.d1))]);
    end
catch ME
    disp(['mpheval default error: ', ME.message]);
end
exit;