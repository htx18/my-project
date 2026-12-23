addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end
m_old = mphload('C:\tmp\Regenerator14_yunnan_cone_solved.mph');
disp('--- Old Model sol1/v1 settings ---');
v1_old = m_old.sol('sol1').feature('v1');
disp(['Old v1 def: ', char(v1_old.getString('clist'))]);

m_new = mphload('d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_cone_verified.mph');
disp('--- New Model sol1/v1 settings ---');
v1_new = m_new.sol('sol1').feature('v1');
disp(['New v1 def: ', char(v1_new.getString('clist'))]);
exit;