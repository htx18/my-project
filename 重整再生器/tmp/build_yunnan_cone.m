% MATLAB script to build and solve the realistic Yunnan cone model
diary('C:\tmp\matlab_log.txt');
addpath('D:\COMSOL60\Multiphysics\mli');

try
    mphstart('localhost', 2036);
catch ME
end

cd('C:\tmp');
disp('Loading Regenerator14_yunnan_single_rectangle.mph...');
model = mphload('Regenerator14_yunnan_single_rectangle.mph');

disp('1. Updating parameters for cone geometry and height-dependent velocity...');
% Base parameters
model.param.set('R_out', '1.25[m]');
model.param.set('H_bed', '4.84[m]');
model.param.set('R_in_top', '1.0[m]');
model.param.set('R_in_bot', '0.75[m]');

% Height-dependent inner radius: R_in(z) = R_in_bot + (R_in_top - R_in_bot)*(z/H_bed)
% Local cross-sectional area: A_cross_z(z) = pi*(R_out^2 - (R_in_bot + (R_in_top - R_in_bot)*(z/H_bed))^2)
% Downward velocity: z_velocity(z) = - M_cat / (rho_b * A_cross_z)
% Since COMSOL allows spatial expressions in physics, we define local variables in model.variable:
try
    model.variable('var1').set('R_in_local', 'R_in_bot + (R_in_top - R_in_bot)*(z/H_bed)');
    model.variable('var1').set('A_cross_local', 'pi*(R_out^2 - R_in_local^2)');
    model.variable('var1').set('u_solid_z', '-(M_cat) / (rho_b * A_cross_local)');
    disp('Defined height-dependent velocity variables in var1!');
catch ME
    disp(['Variable def error: ', ME.message]);
end

disp('2. Replacing rectangle with polygon pol1 (trapezoid)...');
try
    model.geom('geom1').feature.remove('r1');
catch ME
end

try
    model.geom('geom1').feature.remove('pol1');
catch ME
end

model.geom('geom1').feature.create('pol1', 'Polygon');
model.geom('geom1').feature('pol1').set('source', 'table');
% Coordinates: [0.75, 0; 1.25, 0; 1.25, 4.84; 1.00, 4.84]
model.geom('geom1').feature('pol1').set('table', [0.75, 0; 1.25, 0; 1.25, 4.84; 1.00, 4.84]);
model.geom('geom1').run;
disp('Geom1 built with trapezoid pol1!');

disp('3. Rewiring physics boundary conditions to new boundaries...');
% Boundary 1: inner conical screen (r: 0.75->1.00, z: 0->4.84) -> Gas Outlet
% Boundary 2: bottom annulus (z=0, r: 0.75->1.25) -> Catalyst Outlet
% Boundary 3: top annulus (z=4.84, r: 1.00->1.25) -> Catalyst Inlet
% Boundary 4: outer cylindrical wall (r=1.25, z: 0->4.84) -> Gas Inlet

% dl (Darcy's Law):
model.physics('dl').selection.set([1]);
model.physics('dl').feature('inl1').selection.set([4]);
model.physics('dl').feature('out2').selection.set([1]);

% tds (Gas Transport):
model.physics('tds').selection.set([1]);
model.physics('tds').feature('in1').selection.set([4]);
model.physics('tds').feature('out1').selection.set([1]);

% tds2 (Solid Transport):
model.physics('tds2').selection.set([1]);
model.physics('tds2').feature('in1').selection.set([3]);
model.physics('tds2').feature('out1').selection.set([2]);
% Update convection velocity to height-dependent u_solid_z
try
    model.physics('tds2').feature('cdm1').set('u', {'0', '0', 'u_solid_z'});
    disp('Set tds2 convective velocity to u_solid_z!');
catch ME
    disp(['Set tds2 velocity note: ', ME.message]);
end

% ht (Heat Transfer):
model.physics('ht').selection.set([1]);
try model.physics('ht').feature('ifl1').selection.set([3]); catch; end
try model.physics('ht').feature('ifl2').selection.set([4]); catch; end
try model.physics('ht').feature('ofl1').selection.set([1, 2]); catch; end

disp('4. Rebuilding mapped mesh for the trapezoid domain...');
try
    model.mesh('mesh1').run;
    disp('Mesh updated successfully for trapezoid!');
catch ME
    disp(['Mesh update note: ', ME.message]);
end

disp('5. Solving realistic Yunnan cone model...');
try
    model.sol('sol1').runAll;
    disp('*** CONE MODEL SOLVER COMPLETED SUCCESSFULLY! ***');
catch ME
    disp(['Solver run error: ', ME.message]);
end

% Extract and verify results
disp('6. Extracting results...');
try
    d_T = mpheval(model, 'T');
    d_coke = mpheval(model, 'mass_frac_C');
    d_uz = mpheval(model, 'u_solid_z');
    save('Regenerator14_yunnan_cone_res.mat', 'd_T', 'd_coke', 'd_uz');
    disp('Saved cone results to Regenerator14_yunnan_cone_res.mat!');
catch ME
    disp(['mpheval error: ', ME.message]);
end

mphsave(model, 'Regenerator14_yunnan_cone_solved.mph');
disp('Model saved to Regenerator14_yunnan_cone_solved.mph');

diary off;
exit;
