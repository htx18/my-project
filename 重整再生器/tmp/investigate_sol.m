addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end
m_old = mphload('C:\tmp\Regenerator14_yunnan_cone_solved.mph');
disp('--- Old Model sol1 subfeatures ---');
sfeats_old = m_old.sol('sol1').feature.tags;
for i=1:length(sfeats_old)
    disp(['Old: ', char(sfeats_old(i))]);
end

m_new = mphload('d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_cone_verified.mph');
disp('--- New Model sol1 subfeatures ---');
sfeats_new = m_new.sol('sol1').feature.tags;
for i=1:length(sfeats_new)
    disp(['New: ', char(sfeats_new(i))]);
end
exit;