addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end
m_old = mphload('C:\tmp\Regenerator14_yunnan_cone_solved.mph');
disp('=== m_old solution names ===');
stags = m_old.sol.tags;
for i=1:length(stags)
    disp(['Old Sol: ', char(stags(i))]);
end

m_new = mphload('d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_cone_verified.mph');
disp('=== m_new solution names ===');
stags_new = m_new.sol.tags;
for i=1:length(stags_new)
    disp(['New Sol: ', char(stags_new(i))]);
end
exit;