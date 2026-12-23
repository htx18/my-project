addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end
model = mphload('d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_cone_verified.mph');
disp('=== Diagnostic of dataset and plots ===');
try
    pgs = model.result.tags;
    for i=1:length(pgs)
        disp(['PlotGroup: ', char(pgs(i))]);
    end
catch ME
    disp(['PG check error: ', ME.message]);
end
try
    % Check solution directly
    sol = model.sol('sol1');
    info = mphsolinfo(model, 'soltag', 'sol1');
    disp(['Solinfo has solution: ', num2str(info.solvalues)]);
catch ME
    disp(['mphsolinfo error: ', ME.message]);
end
exit;