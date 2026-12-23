% Script to inspect ht subnodes porous1 fluid and porousmatrix
diary('C:\tmp\matlab_log.txt');
addpath('D:\COMSOL60\Multiphysics\mli');

try
    mphstart('localhost', 2036);
catch ME
end

cd('C:\tmp');
model = mphload('Regenerator14_yunnan_single_rectangle.mph');

fid = fopen('C:\tmp\ht_subnodes.txt', 'w');
try
    sub_tags = model.physics('ht').feature('porous1').feature.tags;
    for i = 1:length(sub_tags)
        st = char(sub_tags(i));
        fprintf(fid, 'ht.porous1 subnode: %s (%s)\n', st, char(model.physics('ht').feature('porous1').feature(st).getType));
        try
            props = model.physics('ht').feature('porous1').feature(st).properties;
            for k = 1:length(props)
                pn = char(props(k));
                val = model.physics('ht').feature('porous1').feature(st).getString(pn);
                fprintf(fid, '    ├── Prop %s = %s\n', pn, char(val));
            end
        catch
        end
    end
catch ME
    fprintf(fid, 'ht subnode err: %s\n', ME.message);
end

fclose(fid);
diary off;
exit;
