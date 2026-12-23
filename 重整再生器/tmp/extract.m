% MATLAB LiveLink script for automated execution and data extraction
diary('C:\tmp\matlab_log.txt');
addpath('D:\COMSOL60\Multiphysics\mli');

% Connect to running COMSOL Server
try
    mphstart('localhost', 2036);
    disp('Successfully connected to COMSOL Server on port 2036');
catch ME
    disp(['mphstart info: ', ME.message]);
end

cd('C:\tmp');

% Load Regenerator14.mph
disp('Loading Regenerator14.mph...');
model = mphload('Regenerator14.mph');
disp('Model loaded successfully!');

% Solve the study
try
    disp('Running solver sol1...');
    model.sol('sol1').runAll;
    disp('Solver sol1 completed successfully!');
catch ME
    disp(['Solver error: ', ME.message]);
end

% Evaluate temperature field T
try
    disp('Evaluating temperature field T via mpheval...');
    d_T = mpheval(model, 'T');
    save('Regenerator14_extracted.mat', 'd_T');
    disp('Successfully exported Regenerator14_extracted.mat!');
catch ME
    disp(['mpheval error: ', ME.message]);
end

% Save updated model
try
    mphsave(model, 'Regenerator14_solved.mph');
    disp('Successfully saved Regenerator14_solved.mph!');
catch ME
    disp(['mphsave error: ', ME.message]);
end

disp('MATLAB LiveLink script completed successfully.');
diary off;
exit;
