% Script to thoroughly remove extra geometry features, cleanly rewire boundaries, mesh and solve
diary('C:\tmp\matlab_log.txt');
addpath('D:\COMSOL60\Multiphysics\mli');

try
    mphstart('localhost', 2036);
catch ME
end

cd('C:\tmp');
disp('Loading Regenerator14_yunnan_pure_stage1_solved.mph...');
model = mphload('Regenerator14_yunnan_pure_stage1_solved.mph');

disp('1. Deleting extraneous geometry features r2, r3, ls1, ls2...');
model.geom('geom1').feature.remove('r2');
model.geom('geom1').feature.remove('r3');
model.geom('geom1').feature.remove('ls1');
model.geom('geom1').feature.remove('ls2');
model.geom('geom1').run;
disp('Geometry geom1 finalized with single rectangle r1!');

% Verified new boundary indices:
% Boundary 1: inner wall (r=1.0, z=[0, 4.84]) -> Gas Outlet
% Boundary 2: bottom wall (z=0, r=[1.0, 1.25]) -> Catalyst Outlet
% Boundary 3: top wall (z=4.84, r=[1.0, 1.25]) -> Catalyst Inlet
% Boundary 4: outer wall (r=1.25, z=[0, 4.84]) -> Gas Inlet

disp('2. Rewiring physics boundary conditions to new clean boundaries...');
% Domain is Domain 1
model.physics('dl').selection.set([1]);
model.physics('tds').selection.set([1]);
model.physics('tds2').selection.set([1]);
model.physics('ht').selection.set([1]);

% Darcy Law (dl):
% inl1 (Gas Inlet) -> Boundary 4
model.physics('dl').feature('inl1').selection.set([4]);
% out2 (Gas Outlet) -> Boundary 1 (inner center tube)
model.physics('dl').feature('out2').selection.set([1]);
% deactivate out1 if exists
try model.physics('dl').feature('out1').active(false); catch; end

% Gas Transport (tds):
% in1 (Gas Inflow O2) -> Boundary 4
model.physics('tds').feature('in1').selection.set([4]);
% out1 (Gas Outflow) -> Boundary 1
model.physics('tds').feature('out1').selection.set([1]);

% Solid Transport (tds2):
% in1 (Catalyst Inflow Coke) -> Boundary 3
model.physics('tds2').feature('in1').selection.set([3]);
% out1 (Catalyst Outflow) -> Boundary 2
model.physics('tds2').feature('out1').selection.set([2]);

% Heat Transfer (ht):
% ifl1 (Solid Inflow T) -> Boundary 3
try model.physics('ht').feature('ifl1').selection.set([3]); catch; end
% ifl2 (Gas Inflow T) -> Boundary 4
try model.physics('ht').feature('ifl2').selection.set([4]); catch; end
% ofl1 (Convective Outflow) -> Boundary 1 & 2
try model.physics('ht').feature('ofl1').selection.set([1, 2]); catch; end

disp('3. Rebuilding clean mapped mesh for single rectangle...');
try
    % Reset mesh to single domain mapped mesh
    model.mesh('mesh1').run;
    disp('Mesh updated successfully!');
catch ME
    disp(['Mesh auto-run note: ', ME.message]);
end

disp('4. Solving pure single-rectangle model...');
try
    model.sol('sol1').runAll;
    disp('*** SOLVER COMPLETED SUCCESSFULLY ON PURE SINGLE RECTANGLE! ***');
catch ME
    disp(['Solver run error: ', ME.message]);
end

% Extract and verify results
disp('5. Extracting results...');
try
    d_T = mpheval(model, 'T');
    d_coke = mpheval(model, 'mass_frac_C');
    save('Regenerator14_yunnan_single_rectangle_res.mat', 'd_T', 'd_coke');
    disp('Saved single rectangle results to Regenerator14_yunnan_single_rectangle_res.mat!');
catch ME
    disp(['mpheval error: ', ME.message]);
end

mphsave(model, 'Regenerator14_yunnan_single_rectangle.mph');
disp('Model saved to Regenerator14_yunnan_single_rectangle.mph');

diary off;
exit;
