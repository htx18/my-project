% Script to inspect se1 subfeatures
diary('C:\tmp\matlab_log.txt');
addpath('D:\COMSOL60\Multiphysics\mli');

try
    mphstart('localhost', 2036);
catch ME
end

cd('C:\tmp');
model = mphload('Regenerator14_yunnan_clean_stage1.mph');

fid = fopen('C:\tmp\se1_sub_all.txt', 'w');
try
    se_tags = model.sol('sol1').feature('s1').feature('se1').feature.tags;
    for i = 1:length(se_tags)
        t = char(se_tags(i));
        is_act = model.sol('sol1').feature('s1').feature('se1').feature(t).isActive;
        fprintf(fid, 'se1 Subfeature: %-10s | active=%d | type=%s\n', t, is_act, char(model.sol('sol1').feature('s1').feature('se1').feature(t).getType));
        try
            props = model.sol('sol1').feature('s1').feature('se1').feature(t).properties;
            for k = 1:length(props)
                pn = char(props(k));
                val = model.sol('sol1').feature('s1').feature('se1').feature(t).getString(pn);
                fprintf(fid, '    ├── Prop %s = %s\n', pn, char(val));
            end
        catch
        end
    end
catch ME
    fprintf(fid, 'se1 err: %s\n', ME.message);
end

fclose(fid);
diary off;
exit;
