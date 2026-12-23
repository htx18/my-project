addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end
m_old = mphload('C:\tmp\Regenerator14_yunnan_cone_solved.mph');
disp('Old model se1 features:');
se_feats = m_old.sol('sol1').feature('s1').feature('se1').feature.tags;
for i=1:length(se_feats)
    disp(['Old se: ', char(se_feats(i))]);
end

m_new = mphload('d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_cone_verified.mph');
disp('New model se1 features:');
se_feats_new = m_new.sol('sol1').feature('s1').feature('se1').feature.tags;
for i=1:length(se_feats_new)
    disp(['New se: ', char(se_feats_new(i))]);
end
exit;