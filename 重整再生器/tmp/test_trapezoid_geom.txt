% Script to test Polygon/Cone geometry in geom1
diary('C:\tmp\matlab_log.txt');
addpath('D:\COMSOL60\Multiphysics\mli');

try
    mphstart('localhost', 2036);
catch ME
end

cd('C:\tmp');
disp('Loading Regenerator14_yunnan_single_rectangle.mph...');
model = mphload('Regenerator14_yunnan_single_rectangle.mph');

disp('Replacing rectangle r1 with polygon pol1 (trapezoid)...');
% Vertices of trapezoid in 2D (r, z):
% Top inner: (1.00, 4.84)
% Top outer: (1.25, 4.84)
% Bottom outer: (1.25, 0.00)
% Bottom inner: (0.75, 0.00)

try
    model.geom('geom1').feature.remove('r1');
    disp('Removed r1');
catch ME
end

try
    model.geom('geom1').feature.create('pol1', 'Polygon');
    model.geom('geom1').feature('pol1').set('source', 'table');
    % r-coordinates table: [0.75, 1.25, 1.25, 1.00]
    % z-coordinates table: [0.00, 0.00, 4.84, 4.84]
    model.geom('geom1').feature('pol1').set('table', [0.75, 0; 1.25, 0; 1.25, 4.84; 1.00, 4.84]);
    model.geom('geom1').run;
    disp('Polygon pol1 created and geom1 run successfully!');
catch ME
    disp(['Polygon create error: ', ME.message]);
end

% Inspect new boundaries
try
    b_num = model.geom('geom1').getNBoundaries;
    disp(['New boundaries count: ', num2str(b_num)]);
    for b = 1:b_num
        coord = mphgetcoords(model, 'geom1', 'boundary', b);
        r_min = min(coord(1,:)); r_max = max(coord(1,:));
        z_min = min(coord(2,:)); z_max = max(coord(2,:));
        fprintf('Boundary %d: r=[%6.3f, %6.3f], z=[%6.3f, %6.3f]\n', b, r_min, r_max, z_min, z_max);
    end
catch ME
    disp(['Inspect boundaries error: ', ME.message]);
end

diary off;
exit;
