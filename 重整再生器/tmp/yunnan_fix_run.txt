% MATLAB LiveLink script for Yunnan Regenerator (H1=4.84m, Ra1=1.0m, Ra2=1.25m)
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

disp('Updating parameters for Yunnan geometry (H1=4.84m, Ra1=1.0m, Ra2=1.25m)...');
try
    model.param.set('H_bed', '4.84[m]');
    model.param.set('H', '4.84[m]');
    model.param.set('H1', '4.84[m]');
    model.param.set('R_in', '1.0[m]');
    model.param.set('Ra1', '1.0[m]');
    model.param.set('R_out', '1.25[m]');
    model.param.set('Ra2', '1.25[m]');
    model.param.set('Ra3', '1.375[m]');
    % Scale Q_gas_std with H1 so gas face velocity matches physical design
    model.param.set('Q_gas_std', '7769[m^3/h]*(4.84/1.41)');
    disp('Parameters updated successfully!');
catch ME
    disp(['Param update error: ', ME.message]);
end

disp('Updating geometry...');
try
    model.geom('geom1').feature('r1').set('size', {'Ra2-Ra1', 'H1'});
    model.geom('geom1').feature('r1').set('pos', {'Ra1', '0'});
    model.geom('geom1').feature('r2').set('size', {'Ra2-Ra1', 'H1'});
    model.geom('geom1').feature('r2').set('pos', {'Ra1', '-0.8-H1'});
    model.geom('geom1').feature('r3').set('size', {'Ra3', 'H1*2+0.8'});
    model.geom('geom1').feature('r3').set('pos', {'0', '-0.8-H1'});
    model.geom('geom1').run;
    disp('Geometry geom1 updated successfully!');
catch ME
    disp(['Geometry update error: ', ME.message]);
end

% Solver settings: use robust damping
try
    model.sol('sol1').feature('s1').set('damp', 'constant');
    model.sol('sol1').feature('s1').set('dampconst', 0.5);
    model.sol('sol1').feature('s1').set('maxiter', 150);
catch ME
    disp(['Solver setting note: ', ME.message]);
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
    save('Regenerator14_yunnan_T.mat', 'd_T_yunnan');
    disp('Successfully exported T!');
catch ME
    disp(['mpheval T error: ', ME.message]);
end

% Extract Coke mass fraction mass_frac_C
try
    disp('Evaluating mass_frac_C via mpheval...');
    d_coke_yunnan = mpheval(model, 'mass_frac_C');
    save('Regenerator14_yunnan_coke.mat', 'd_coke_yunnan');
    disp('Successfully exported coke!');
catch ME
    disp(['mpheval coke error: ', ME.message]);
end

% Save model
try
    mphsave(model, 'Regenerator14_yunnan_solved.mph');
    disp('Successfully saved Regenerator14_yunnan_solved.mph!');
catch ME
    disp(['mphsave error: ', ME.message]);
end

disp('MATLAB LiveLink Yunnan execution completed successfully.');
diary off;
exit;
