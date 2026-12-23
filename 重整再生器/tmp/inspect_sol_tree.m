addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end

m = mphload('C:\tmp\Regenerator14_yunnan_cone_solved.mph');

disp('=== Sol1 tree in OK model ===');
stags = m.sol('sol1').feature.tags;
for i = 1:length(stags)
    st = char(stags(i));
    disp(['  Feature: ', st, ' (', char(m.sol('sol1').feature(st).getType), ')']);
    subtags = m.sol('sol1').feature(st).feature.tags;
    for j = 1:length(subtags)
        sbt = char(subtags(j));
        disp(['    -> SubFeature: ', sbt, ' (', char(m.sol('sol1').feature(st).feature(sbt).getType), ')']);
    end
end

disp('=== Dependent variables v1 in OK model ===');
vtags = m.sol('sol1').feature('v1').feature.tags;
for i = 1:length(vtags)
    vt = char(vtags(i));
    disp(['    v1 feature: ', vt]);
end

exit;
