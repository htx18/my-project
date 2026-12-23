% MATLAB LiveLink script for Yunnan single-stage regenerator model (H=4.84m, Rin=1.0m, Rout=1.25m)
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

% Update parameters to Yunnan single-stage specifications
disp('Updating parameters to Yunnan 4.84m single-stage geometry...');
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

% Update geometry features
disp('Updating geometry features...');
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
    d_T_yunnan = mpheval(model, 'T');
    save('Regenerator14_yunnan_extracted.mat', 'd_T_yunnan');
    disp('Successfully exported T to Regenerator14_yunnan_extracted.mat!');
catch ME
    disp(['mpheval T error: ', ME.message]);
end

% Extract Coke mass fraction mass_frac_C if available
try
    disp('Evaluating mass_frac_C via mpheval...');
    d_coke_yunnan = mpheval(model, 'mass_frac_C');
    save('Regenerator14_yunnan_coke.mat', 'd_coke_yunnan');
    disp('Successfully exported coke to Regenerator14_yunnan_coke.mat!');
catch ME
    disp(['mpheval coke error: ', ME.message]);
end

% Save Yunnan model
try
    mphsave(model, 'Regenerator14_yunnan.mph');
    disp('Successfully saved Regenerator14_yunnan.mph!');
catch ME
    disp(['mphsave error: ', ME.message]);
end

disp('MATLAB LiveLink Yunnan single-stage script completed successfully.');
diary off;
exit;
