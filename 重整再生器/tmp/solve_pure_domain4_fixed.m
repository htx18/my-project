% Script to restrict physics domain selections to Domain 4 and solve
diary('C:\tmp\matlab_log.txt');
addpath('D:\COMSOL60\Multiphysics\mli');

try
    mphstart('localhost', 2036);
catch ME
end

cd('C:\tmp');
disp('Loading Regenerator14_yunnan_clean_stage1.mph...');
model = mphload('Regenerator14_yunnan_clean_stage1.mph');

disp('Setting physics level domain selection to Domain 4...');
% Since subfeatures porous1 and cdm1 automatically inherit from the physics parent,
% setting the physics-level selection to [4] restricts the entire physics to Domain 4!
model.physics('dl').selection.set([4]);
model.physics('tds').selection.set([4]);
model.physics('tds2').selection.set([4]);
model.physics('ht').selection.set([4]);

% Also ensure tds2 catalyst outlet is boundary 10 (bottom of Domain 4)
model.physics('tds2').feature('out1').selection.set([10]);
disp('Set tds2.out1 strictly to boundary 10.');

% Solver settings
disp('Configuring solver settings...');
model.sol('sol1').feature('s1').feature('se1').set('maxsegiter', 200);
model.sol('sol1').feature('s1').feature('se1').feature('ssDef').set('subdamp', 0.8);

disp('Re-running mesh...');
try
    model.mesh('mesh1').run;
    disp('Mesh successfully updated!');
catch ME
    disp(['Mesh note: ', ME.message]);
end

disp('Solving pure Domain 4 single-stage model...');
try
    model.sol('sol1').runAll;
    disp('*** SOLVER COMPLETED SUCCESSFULLY ON PURE DOMAIN 4! ***');
catch ME
    disp(['Solver run error: ', ME.message]);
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
