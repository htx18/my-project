addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end
m_old = mphload('C:\tmp\Regenerator14_yunnan_cone_solved.mph');
disp('Old model sol1/s1 status:');
disp(['  Old subdamp: ', char(m_old.sol('sol1').feature('s1').feature('se1').feature('ssDef').getString('subdamp'))]);

m_new = mphload('d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_cone_verified.mph');
disp('New model sol1/s1 status:');
disp(['  New subdamp: ', char(m_new.sol('sol1').feature('s1').feature('se1').feature('ssDef').getString('subdamp'))]);
exit;