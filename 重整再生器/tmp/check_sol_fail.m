addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end

m = mphload('d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_cone_verified.mph');
info = mphsolinfo(m);
disp('FAIL Model Sol Info:');
disp(info);

% 检查解算状态
try
    vals = mphgetu(m);
    fprintf('Solution Vector Length: %d\n', length(vals));
catch ME
    disp(['mphgetu failed: ', ME.message]);
end

exit;
