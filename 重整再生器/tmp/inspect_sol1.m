% Script to inspect solver configuration (sol1)
diary('C:\tmp\matlab_log.txt');
addpath('D:\COMSOL60\Multiphysics\mli');

try
    mphstart('localhost', 2036);
catch ME
end

cd('C:\tmp');
model = mphload('Regenerator14_yunnan_clean_stage1.mph');

fid = fopen('C:\tmp\solver_details.txt', 'w');
fprintf(fid, '=== Solver sol1 Details ===\n\n');

try
    s_feats = model.sol('sol1').feature.tags;
    for i = 1:length(s_feats)
        st = char(s_feats(i));
        st_type = char(model.sol('sol1').feature(st).getType);
        fprintf(fid, 'Sol Feature: %s (%s)\n', st, st_type);
        try
            sub_feats = model.sol('sol1').feature(st).feature.tags;
            for j = 1:length(sub_feats)
                subt = char(sub_feats(j));
                sub_type = char(model.sol('sol1').feature(st).feature(subt).getType);
                fprintf(fid, '   ├── Sub-Feature: %s (%s)\n', subt, sub_type);
                try
                    props = model.sol('sol1').feature(st).feature(subt).properties;
                    for k = 1:length(props)
                        pn = char(props(k));
                        val = model.sol('sol1').feature(st).feature(subt).getString(pn);
                        fprintf(fid, '   │     Prop %s = %s\n', pn, char(val));
                    end
                catch
                end
            end
        catch
        end
    end
catch ME
    fprintf(fid, 'Sol err: %s\n', ME.message);
end

fclose(fid);
diary off;
exit;
