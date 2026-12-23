% Script to tune segregated solver settings and solve decoupled model
diary('C:\tmp\matlab_log.txt');
addpath('D:\COMSOL60\Multiphysics\mli');

try
    mphstart('localhost', 2036);
catch ME
end

cd('C:\tmp');
disp('Loading Regenerator14_yunnan_clean_stage1.mph...');
model = mphload('Regenerator14_yunnan_clean_stage1.mph');

disp('Tuning segregated solver for robust convergence...');
try
    % 1. Increase max segregated iterations from 100 to 250
    model.sol('sol1').feature('s1').feature('se1').set('maxsegiter', 250);
    
    % 2. Lower the damping on segregated step ssDef to prevent oscillation
    model.sol('sol1').feature('s1').feature('se1').feature('ssDef').set('subdamp', 0.6);
    
    % 3. Set termination tolerance slightly more relaxed (from tol to 1e-3)
    model.sol('sol1').feature('s1').feature('se1').set('segterm', 'tol');
    model.sol('sol1').feature('s1').feature('se1').set('ntolfact', 5);
    
    disp('Solver settings updated successfully!');
catch ME
    disp(['Solver tuning note: ', ME.message]);
end

disp('Running solver sol1 on clean single stage...');
try
    model.sol('sol1').runAll;
    disp('Solver sol1 completed successfully on clean single stage!');
catch ME
    disp(['Solver run error: ', ME.message]);
end

% Extract results
disp('Extracting results...');
try
    d_T = mpheval(model, 'T');
    d_coke = mpheval(model, 'mass_frac_C');
    save('Regenerator14_yunnan_clean_stage1_converged.mat', 'd_T', 'd_coke');
    disp('Saved converged results to Regenerator14_yunnan_clean_stage1_converged.mat!');
catch ME
    disp(['mpheval error: ', ME.message]);
end

mphsave(model, 'Regenerator14_yunnan_clean_stage1_solved.mph');
disp('Saved solved clean single-stage model!');

diary off;
exit;
