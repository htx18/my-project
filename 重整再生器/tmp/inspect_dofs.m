addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end

m = mphload('d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_cone_verified.mph');

disp('=== Investigating why DOFs are 0 in v1 ===');
v1 = m.sol('sol1').feature('v1');
fnames = v1.feature.tags;
for i = 1:length(fnames)
    fn = char(fnames(i));
    feat = v1.feature(fn);
    try
        scal = feat.getString('scalemethod');
    catch
        scal = 'N/A';
    end
    try
        comp = feat.getString('geom');
    catch
        comp = 'N/A';
    end
    disp(['Variable: ', fn, ' | geom: ', comp, ' | scale: ', scal]);
end

disp('=== Sol1 attach and solve ===');
m.sol('sol1').attach('std1');
m.sol('sol1').createSolution;
disp(['Size after createSolution: ', num2str(m.sol('sol1').size)]);

exit;
