addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end

m = mphload('C:\tmp\Regenerator14_yunnan_single_rectangle.mph');
disp('=== Regenerator14_yunnan_single_rectangle.mph ===');
disp(['sol1 size: ', num2str(m.sol('sol1').size)]);
disp(['geom1 features: ', strjoin(string(m.geom('geom1').feature.tags), ', ')]);
try
    disp(['dl domain: ', num2str(m.physics('dl').selection.entities')]);
catch
end

exit;
