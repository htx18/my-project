% Script to inspect se1 sub-steps
diary('C:\tmp\matlab_log.txt');
addpath('D:\COMSOL60\Multiphysics\mli');

try
    mphstart('localhost', 2036);
catch ME
end

cd('C:\tmp');
model = mphload('Regenerator14_yunnan_clean_stage1.mph');

fid = fopen('C:\tmp\se1_steps.txt', 'w');
try
    se_tags = model.sol('sol1').feature('s1').feature('se1').feature.tags;
    for i = 1:length(se_tags)
        t = char(se_tags(i));
        fprintf(fid, 'Segregated Step: %s (%s)\n', t, char(model.sol('sol1').feature('s1').feature('se1').feature(t).getType));
        try
            vars = model.sol('sol1').feature('s1').feature('se1').feature(t).getStringArray('vars');
            fprintf(fid, '   vars = {%s}\n', strjoin(string(vars), ', '));
        catch
        end
    end
catch ME
    fprintf(fid, 'se1 err: %s\n', ME.message);
end

fclose(fid);
diary off;
exit;
