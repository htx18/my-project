% Script to inspect domains in geom1
diary('C:\tmp\matlab_log.txt');
addpath('D:\COMSOL60\Multiphysics\mli');

try
    mphstart('localhost', 2036);
catch ME
end

cd('C:\tmp');
model = mphload('Regenerator14_yunnan_clean_stage1.mph');

fid = fopen('C:\tmp\domains_coords.txt', 'w');
for d = 1:6
    try
        coord = mphgetcoords(model, 'geom1', 'domain', d);
        r_min = min(coord(1,:)); r_max = max(coord(1,:));
        z_min = min(coord(2,:)); z_max = max(coord(2,:));
        fprintf(fid, 'Domain %d: r=[%6.3f, %6.3f], z=[%6.3f, %6.3f]\n', d, r_min, r_max, z_min, z_max);
    catch
    end
end
fclose(fid);
diary off;
exit;
