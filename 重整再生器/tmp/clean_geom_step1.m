% Script to thoroughly remove extra geometry features and inspect new entities
diary('C:\tmp\matlab_log.txt');
addpath('D:\COMSOL60\Multiphysics\mli');

try
    mphstart('localhost', 2036);
catch ME
end

cd('C:\tmp');
disp('Loading Regenerator14_yunnan_pure_stage1_solved.mph...');
model = mphload('Regenerator14_yunnan_pure_stage1_solved.mph');

fid = fopen('C:\tmp\clean_geom_step1.txt', 'w');
fprintf(fid, '=== Removing r2, r3, ls1, ls2 from geom1 ===\n');

% Check current features in geom1
feats = model.geom('geom1').feature.tags;
for i = 1:length(feats)
    ft = char(feats(i));
    fprintf(fid, 'Feature before: %s (%s)\n', ft, char(model.geom('geom1').feature(ft).getType));
end

% Try removing or deactivating r2, r3, ls1, ls2
remove_list = {'r2', 'r3', 'ls1', 'ls2'};
for i = 1:length(remove_list)
    tag = remove_list{i};
    try
        model.geom('geom1').feature.remove(tag);
        fprintf(fid, 'Successfully removed %s\n', tag);
    catch ME
        try
            model.geom('geom1').feature(tag).active(false);
            fprintf(fid, 'Deactivated %s (cannot remove: %s)\n', tag, ME.message);
        catch ME2
            fprintf(fid, 'Failed %s: %s\n', tag, ME2.message);
        end
    end
end

% Run geom1
try
    model.geom('geom1').run;
    fprintf(fid, 'geom1 run SUCCESS!\n');
catch ME
    fprintf(fid, 'geom1 run FAIL: %s\n', ME.message);
end

% Check new domains and boundaries
try
    d_num = model.geom('geom1').getNDomains;
    b_num = model.geom('geom1').getNBoundaries;
    fprintf(fid, 'New geom1: Domains=%d, Boundaries=%d\n', d_num, b_num);
    
    for b = 1:b_num
        coord = mphgetcoords(model, 'geom1', 'boundary', b);
        r_min = min(coord(1,:)); r_max = max(coord(1,:));
        z_min = min(coord(2,:)); z_max = max(coord(2,:));
        fprintf(fid, '  Boundary %d: r=[%6.3f, %6.3f], z=[%6.3f, %6.3f]\n', b, r_min, r_max, z_min, z_max);
    end
catch ME
    fprintf(fid, 'Inspect new entities FAIL: %s\n', ME.message);
end

fclose(fid);
diary off;
exit;
