addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end
m_old = mphload('C:\tmp\Regenerator14_yunnan_cone_solved.mph');
disp('=== Working model study settings ===');
s1_old = m_old.study('std1').feature('stat');
disp(['Physics disabled in study: ', char(s1_old.getString('physicsdisabled'))]);

m_new = mphload('d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_cone_verified.mph');
disp('=== New model study settings ===');
s1_new = m_new.study('std1').feature('stat');
disp(['Physics disabled in new study: ', char(s1_new.getString('physicsdisabled'))]);
exit;