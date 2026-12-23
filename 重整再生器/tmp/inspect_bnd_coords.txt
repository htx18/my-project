% Script to inspect boundary coordinates for entities in geom1
diary('C:\tmp\matlab_log.txt');
addpath('D:\COMSOL60\Multiphysics\mli');

try
    mphstart('localhost', 2036);
catch ME
end

cd('C:\tmp');
model = mphload('Regenerator14.mph');

fid = fopen('C:\tmp\bnd_coords.txt', 'w');
fprintf(fid, '=== Boundary Entity Coordinates ===\n');

% Inspect boundaries 1 to 20
for b = 1:20
    try
        coord = mphgetcoords(model, 'geom1', 'boundary', b);
        % coord is 2xN
        r_min = min(coord(1,:)); r_max = max(coord(1,:));
        z_min = min(coord(2,:)); z_max = max(coord(2,:));
        fprintf(fid, 'Boundary %2d: r=[%6.3f, %6.3f], z=[%6.3f, %6.3f]\n', b, r_min, r_max, z_min, z_max);
    catch ME
    end
end

fclose(fid);
diary off;
exit;
