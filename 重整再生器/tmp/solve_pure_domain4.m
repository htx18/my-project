% Script to restrict all physics domains strictly to Domain 4 (Pure Single Stage Bed)
diary('C:\tmp\matlab_log.txt');
addpath('D:\COMSOL60\Multiphysics\mli');

try
    mphstart('localhost', 2036);
catch ME
end

cd('C:\tmp');
disp('Loading Regenerator14_yunnan_clean_stage1.mph...');
model = mphload('Regenerator14_yunnan_clean_stage1.mph');

disp('Restricting all physics and subfeatures strictly to Domain 4 (Single Stage: r=[1, 1.25], z=[0, 4.84])...');

% 1. Set main physics domain selection to [4] only!
model.physics('dl').selection.set([4]);
model.physics('tds').selection.set([4]);
model.physics('tds2').selection.set([4]);
model.physics('ht').selection.set([4]);

% 2. In each physics, set porous / cdm / reactions to [4] only
model.physics('dl').feature('porous1').selection.set([4]);
model.physics('dl').feature('init1').selection.set([4]);

model.physics('tds').feature('cdm1').selection.set([4]);
model.physics('tds').feature('init1').selection.set([4]);
model.physics('tds').feature('reac1').selection.set([4]);

model.physics('tds2').feature('cdm1').selection.set([4]);
model.physics('tds2').feature('init1').selection.set([4]);
model.physics('tds2').feature('reac1').selection.set([4]);

model.physics('ht').feature('porous1').selection.set([4]);

% 3. Set Outflow on catalyst bottom boundary of Domain 4:
% For Domain 4, bottom boundary is boundary 10 (z=0, r=[1, 1.25])
model.physics('tds2').feature('out1').selection.set([10]);
disp('Set tds2.out1 strictly to boundary 10 (bottom of domain 4)');

% 4. Solver settings: reset to standard robust segregated solver
model.sol('sol1').feature('s1').feature('se1').set('maxsegiter', 200);
model.sol('sol1').feature('s1').feature('se1').feature('ssDef').set('subdamp', 0.8);

disp('Re-running mesh...');
try
    model.mesh('mesh1').run;
    disp('Mesh updated successfully!');
catch ME
    disp(['Mesh error: ', ME.message]);
end

disp('Running solver sol1 strictly on Domain 4...');
try
    model.sol('sol1').runAll;
    disp('SOLVER SOL1 COMPLETED SUCCESSFULLY ON PURE DOMAIN 4!');
catch ME
    disp(['Solver error: ', ME.message]);
end

% Extract and verify results
disp('Extracting results...');
try
    d_T = mpheval(model, 'T', 'selection', 4);
    d_coke = mpheval(model, 'mass_frac_C', 'selection', 4);
    save('Regenerator14_yunnan_pure_stage1_res.mat', 'd_T', 'd_coke');
    disp('Saved pure stage 1 results to Regenerator14_yunnan_pure_stage1_res.mat!');
catch ME
    disp(['mpheval error: ', ME.message]);
end

mphsave(model, 'Regenerator14_yunnan_pure_stage1_solved.mph');
disp('Model saved to Regenerator14_yunnan_pure_stage1_solved.mph');

diary off;
exit;
