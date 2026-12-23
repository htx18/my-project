% MATLAB script to test mphstart with verbose output
diary('C:\tmp\matlab_log.txt');
addpath('D:\COMSOL60\Multiphysics\mli');

fprintf('Connecting to COMSOL server localhost:2036...\n');
try
    mphstart('localhost', 2036);
    fprintf('mphstart call finished.\n');
catch ME
    fprintf('mphstart error: %s\n', ME.message);
end

try
    model = mphload('C:\tmp\Regenerator14.mph');
    fprintf('Successfully loaded model Regenerator14.mph!\n');
    fprintf('Model tags: %s\n', char(model.tag));
catch ME
    fprintf('mphload error: %s\n', ME.message);
end

diary off;
exit;
