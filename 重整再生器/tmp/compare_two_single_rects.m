addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end

m_new = mphload('d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_single_rectangle_rebuilt.mph');
info_new = mphsolinfo(m_new);
disp('REBUILT MODEL SOL INFO:');
disp(info_new);

m_ref = mphload('d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_single_rectangle.mph');
info_ref = mphsolinfo(m_ref);
disp('REFERENCE MODEL SOL INFO:');
disp(info_ref);

% 提取温度极值核验
try
    u_new = mphgetu(m_new);
    u_ref = mphgetu(m_ref);
    disp(['New DOFs length: ', num2str(length(u_new))]);
    disp(['Ref DOFs length: ', num2str(length(u_ref))]);
    disp(['DOF diff norm: ', num2str(norm(u_new - u_ref))]);
catch ME
    disp(['mphgetu error: ', ME.message]);
end

exit;
