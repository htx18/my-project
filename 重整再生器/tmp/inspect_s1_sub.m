% Script to inspect all subfeatures of s1
diary('C:\tmp\matlab_log.txt');
addpath('D:\COMSOL60\Multiphysics\mli');

try
    mphstart('localhost', 2036);
catch ME
end

cd('C:\tmp');
model = mphload('Regenerator14_yunnan_clean_stage1.mph');

fid = fopen('C:\tmp\s1_subfeatures.txt', 'w');
try
    sub_tags = model.sol('sol1').feature('s1').feature.tags;
    for i = 1:length(sub_tags)
        t = char(sub_tags(i));
        is_act = model.sol('sol1').feature('s1').feature(t).isActive;
        fprintf(fid, 'Subfeature: %-10s | active=%d | type=%s\n', t, is_act, char(model.sol('sol1').feature('s1').feature(t).getType));
    end
catch ME
    fprintf(fid, 's1 err: %s\n', ME.message);
end

fclose(fid);
diary off;
exit;
