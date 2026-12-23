addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end
model = mphload('d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_cone_verified.mph');
disp('=== Study and Solution Detailed Inspection ===');
std_tags = model.study.tags;
for i=1:length(std_tags)
    disp(['Study: ', char(std_tags(i))]);
end
try
    % Check solution state
    sol = model.sol('sol1');
    disp(['Sol1 has solution data: ', num2str(sol.hasSolution)]);
catch ME
    disp(['Check sol1 error: ', ME.message]);
end
try
    % Check what study step sol1 belongs to
    st_info = model.sol('sol1').feature;
    sfeats = st_info.tags;
    for k=1:length(sfeats)
        disp(['  Sol Feature: ', char(sfeats(k)), ' Type: ', char(st_info(char(sfeats(k))).getType)]);
    end
catch ME
    disp(['Sol feature inspect error: ', ME.message]);
end
exit;