% MATLAB LiveLink script to modify r1 height to H1/2, solve, and extract results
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

% Modify rectangle r1 height to H1/2
disp('Modifying rectangle r1 height to H1/2...');
try
    model.geom('geom1').feature('r1').set('size', {'Ra2-Ra1', 'H1/2'});
    model.geom('geom1').run;
    disp('Geometry updated successfully!');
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

% Extract modified temperature field T
try
    disp('Evaluating temperature field T via mpheval...');
    d_T_modified = mpheval(model, 'T');
    save('Regenerator14_modified_extracted.mat', 'd_T_modified');
    disp('Successfully exported Regenerator14_modified_extracted.mat!');
catch ME
    disp(['mpheval error: ', ME.message]);
end

% Save modified model
try
    mphsave(model, 'Regenerator14_modified.mph');
    disp('Successfully saved Regenerator14_modified.mph!');
catch ME
    disp(['mphsave error: ', ME.message]);
end

disp('MATLAB LiveLink script completed successfully.');
diary off;
exit;
