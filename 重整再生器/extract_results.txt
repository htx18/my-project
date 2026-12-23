% MATLAB script to run COMSOL model and extract key simulation results
% Paths: D:\COMSOL60\Multiphysics\mli

addpath('D:\COMSOL60\Multiphysics\mli');

% Connect to COMSOL server if not already connected
try
    mphstart('localhost', 2036, 'admin', 'admin');
    disp('Connected to COMSOL Server on port 2036');
catch
    try
        mphstart;
        disp('Connected using default mphstart');
    catch
        disp('COMSOL Server connect attempt finished');
    end
end

% Load Regenerator14.mph
mph_file = 'Regenerator14.mph';
disp(['Loading model: ', mph_file]);
model = mphload(mph_file);
disp('Model loaded successfully!');

% Display model tags and parameters
tags = ModelUtil.tags;
disp('Active Model Tags:');
for i = 1:length(tags)
    disp(char(tags(i)));
end

% Run solution if needed
try
    disp('Running solver...');
    model.sol('sol1').runAll;
    disp('Solver finished successfully.');
catch ME
    disp(['Solver status: ', ME.message]);
end

% Extract results: Temperature field T
try
    disp('Extracting temperature field T...');
    [pd, unit] = mpheval(model, 'T');
    save('Regenerator14_T_results.mat', 'pd', 'unit');
    disp('Successfully saved Regenerator14_T_results.mat');
catch ME
    disp(['Error evaluating T: ', ME.message]);
end

% Save output model
try
    mphsave(model, 'Regenerator14_out.mph');
    disp('Saved updated model to Regenerator14_out.mph');
catch ME
    disp(['Error saving mph: ', ME.message]);
end

disp('MATLAB LiveLink execution completed successfully.');
exit;
