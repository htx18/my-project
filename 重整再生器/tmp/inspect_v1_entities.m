addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end

m = mphload('d:\资料-重整\学习资料\重整再生器\tmp\step3_final_cone_verified.mph');
disp('=== Checking why sol1 size is 0 ===');
v1 = m.sol('sol1').feature('v1');
disp(['v1 active: ', num2str(v1.isActive)]);

% 查看 v1 的子节点
vsub = string(v1.feature.tags);
for i = 1:length(vsub)
    vt = char(vsub(i));
    vf = v1.feature(vt);
    disp(['  Sub: ', vt, ' (', char(vf.getType), ')']);
    try
        disp(['    active: ', num2str(vf.isActive)]);
    catch
    end
    try
        disp(['    entities: ', num2str(vf.selection.entities')]);
    catch
    end
end

disp('=== Checking Study Step stat ===');
stat = m.study('std1').feature('stat');
disp(['stat active: ', num2str(stat.isActive)]);

exit;
