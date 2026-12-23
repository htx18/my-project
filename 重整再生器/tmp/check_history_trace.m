addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end
disp('=== 1. Trace: Qilu -> Single Rectangle ===');
m_mid = mphload('C:\tmp\Regenerator14_yunnan_single_rectangle.mph');
disp('m_mid loaded successfully.');
disp(['m_mid T size: ', num2str(size(mpheval(m_mid, 'T').d1))]);

disp('=== 2. Trace: Single Rectangle -> Conical Bed ===');
m_cone = mphload('C:\tmp\Regenerator14_yunnan_cone_solved.mph');
disp(['m_cone T size: ', num2str(size(mpheval(m_cone, 'T').d1))]);
exit;