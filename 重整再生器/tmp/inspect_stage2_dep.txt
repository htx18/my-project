% Script to inspect second stage dependencies across physics, couplings, mesh and solver
diary('C:\tmp\matlab_log.txt');
addpath('D:\COMSOL60\Multiphysics\mli');

try
    mphstart('localhost', 2036);
catch ME
end

cd('C:\tmp');
model = mphload('Regenerator14_yunnan_process_solved.mph');

fid = fopen('C:\tmp\stage2_dependencies.txt', 'w');
fprintf(fid, '=== Second Stage Dependency Inspection ===\n\n');

% 1. Inspect physics features that might refer to stage 2 or aveop2/bndsim
p_tags = model.physics.tags;
for i = 1:length(p_tags)
    pt = char(p_tags(i));
    fprintf(fid, 'Physics: %s\n', pt);
    feats = model.physics(pt).feature.tags;
    for j = 1:length(feats)
        ft = char(feats(j));
        ft_type = char(model.physics(pt).feature(ft).getType);
        fprintf(fid, '  Feature %-15s (%s)\n', ft, ft_type);
        try
            props = model.physics(pt).feature(ft).properties;
            for k = 1:length(props)
                pn = char(props(k));
                val = model.physics(pt).feature(ft).getString(pn);
                if contains(char(val), 'aveop') || contains(char(val), 'bndsim') || contains(char(val), 'stage') || contains(char(val), 'in2') || contains(char(val), 'inl2') || contains(char(val), 'out2')
                    fprintf(fid, '    ├── Prop %s = %s\n', pn, char(val));
                end
            end
        catch
        end
    end
end

fclose(fid);
diary off;
exit;
