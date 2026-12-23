addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end
m_old = mphload('C:\tmp\Regenerator14_yunnan_cone_solved.mph');
disp('=== C:\tmp\Regenerator14_yunnan_cone_solved.mph ===');
try
    t_old = mpheval(m_old, 'T');
    disp(['Old solved model T size: ', num2str(size(t_old.d1))]);
    disp(['Old solved model T range: ', num2str(min(t_old.d1)), ' to ', num2str(max(t_old.d1))]);
catch ME
    disp(['Old model eval error: ', ME.message]);
end
disp(['Old model dset1 solution tag: ', char(m_old.result.dataset('dset1').getString('solution'))]);
disp(['Old model sol1 solution tag: ', char(m_old.sol('sol1').getType)]);

m_new = mphload('d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_cone_verified.mph');
disp('=== New verified model ===');
disp(['New model dset1 solution tag: ', char(m_new.result.dataset('dset1').getString('solution'))]);
exit;