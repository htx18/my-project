addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end
model = mphload('d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_cone_verified.mph');
disp('=== Checking results plots ===');
try
    % Let us check pg1 or pg2
    model.result('pg1').run;
    disp('pg1 ran successfully');
catch ME
    disp(['pg1 error: ', ME.message]);
end
try
    % Check what pg1 contains
    pfeats = model.result('pg1').feature.tags;
    for j=1:length(pfeats)
        disp(['  pg1 feature: ', char(pfeats(j))]);
    end
catch ME
    disp(['pg1 feature error: ', ME.message]);
end
exit;