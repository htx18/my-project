addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end
m_ok = mphload('C:\tmp\Regenerator14_yunnan_cone_solved.mph');
disp('=== m_ok sol1 features ===');
s_feats = m_ok.sol('sol1').feature.tags;
for i=1:length(s_feats)
    disp(['  Sol: ', char(s_feats(i))]);
end
try
    disp(['m_ok sol1/s1/fc1 factor: ', char(m_ok.sol('sol1').feature('s1').feature('fc1').getString('factor'))]);
catch ME
    disp(['fc1 note: ', ME.message]);
end
exit;