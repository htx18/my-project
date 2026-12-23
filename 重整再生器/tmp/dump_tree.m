addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end
m_old = mphload('C:\tmp\Regenerator14_yunnan_cone_solved.mph');
disp('=== m_old Studies and Physics in Study ===');
m_old.study('std1').feature('stat').properties
disp('=== m_old Physics selections ===');
disp(['dl doms: ', num2str(m_old.physics('dl').selection.entities')]);
disp(['tds doms: ', num2str(m_old.physics('tds').selection.entities')]);
disp(['tds2 doms: ', num2str(m_old.physics('tds2').selection.entities')]);
disp(['ht doms: ', num2str(m_old.physics('ht').selection.entities')]);

m_new = mphload('d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_cone_verified.mph');
disp('=== m_new Physics selections ===');
disp(['dl doms: ', num2str(m_new.physics('dl').selection.entities')]);
disp(['tds doms: ', num2str(m_new.physics('tds').selection.entities')]);
disp(['tds2 doms: ', num2str(m_new.physics('tds2').selection.entities')]);
disp(['ht doms: ', num2str(m_new.physics('ht').selection.entities')]);
exit;