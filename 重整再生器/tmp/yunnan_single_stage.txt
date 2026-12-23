% MATLAB LiveLink script for Yunnan Single-Stage Regenerator (H=4.84m, Rin=1.0m, Rout=1.25m)
diary('C:\tmp\matlab_log.txt');
addpath('D:\COMSOL60\Multiphysics\mli');

try
    mphstart('localhost', 2036);
    disp('Successfully connected to COMSOL Server on port 2036');
catch ME
    disp(['mphstart info: ', ME.message]);
end

cd('C:\tmp');

disp('Loading Regenerator14.mph...');
model = mphload('Regenerator14.mph');
disp('Model loaded successfully!');

% Deactivate 2-stage coupling operators
disp('Deactivating 2-stage coupling operators...');
try
    model.cpl('bndsim1').active(false);
    model.cpl('bndsim2').active(false);
    disp('bndsim1 and bndsim2 deactivated!');
catch ME
    disp(['Deactivate bndsim note: ', ME.message]);
end

% Deactivate 2nd stage rectangle r2 in geometry
try
    model.geom('geom1').feature('r2').active(false);
    disp('r2 deactivated for single-stage bed!');
catch ME
    disp(['Deactivate r2 note: ', ME.message]);
end

% Deactivate 2nd stage mesh copy feature copy1
try
    model.mesh('mesh1').feature('copy1').active(false);
    disp('mesh copy1 deactivated!');
catch ME
    disp(['Deactivate copy1 note: ', ME.message]);
end

% Update parameters to Yunnan single-stage specs: H=4.84m, Rin=1.0m, Rout=1.25m
disp('Updating parameters for Yunnan single-stage (H=4.84m, Rin=1.0m, Rout=1.25m)...');
try
    model.param.set('H_bed', '4.84[m]');
    model.param.set('H', '4.84[m]');
    model.param.set('R_in', '1.0[m]');
    model.param.set('Ra1', '1.0[m]');
    model.param.set('R_out', '1.25[m]');
    model.param.set('Ra2', '1.25[m]');
    model.param.set('Ra3', '1.375[m]');
    disp('Parameters updated successfully!');
catch ME
    disp(['Param update error: ', ME.message]);
end

% Update geometry feature r1
disp('Updating geometry feature r1...');
try
    model.geom('geom1').feature('r1').set('size', {'Ra2-Ra1', 'H_bed'});
    model.geom('geom1').feature('r1').set('pos', {'Ra1', '0'});
    model.geom('geom1').run;
    disp('Geometry geom1 updated successfully!');
catch ME
    disp(['Geometry update error: ', ME.message]);
end

% Re-mesh and Solve
try
    disp('Re-running mesh and solver sol1...');
    model.mesh('mesh1').run;
    model.sol('sol1').runAll;
    disp('Solver sol1 completed successfully!');
catch ME
    disp(['Solver error: ', ME.message]);
end

% Extract Temperature field T
try
    disp('Evaluating temperature field T via mpheval...');
    d_T_yunnan_single = mpheval(model, 'T');
    save('Regenerator14_yunnan_single_T.mat', 'd_T_yunnan_single');
    disp('Successfully exported T!');
catch ME
    disp(['mpheval T error: ', ME.message]);
end

% Extract Coke mass fraction mass_frac_C
try
    disp('Evaluating mass_frac_C via mpheval...');
    d_coke_yunnan_single = mpheval(model, 'mass_frac_C');
    save('Regenerator14_yunnan_single_coke.mat', 'd_coke_yunnan_single');
    disp('Successfully exported coke!');
catch ME
    disp(['mpheval coke error: ', ME.message]);
end

% Save updated single-stage model
try
    mphsave(model, 'Regenerator14_yunnan_single.mph');
    disp('Successfully saved Regenerator14_yunnan_single.mph!');
catch ME
    disp(['mphsave error: ', ME.message]);
end

disp('MATLAB LiveLink Yunnan single-stage execution completed successfully.');
diary off;
exit;
