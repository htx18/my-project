% Script to cleanly deactivate/remove aveop1 and any orphan cpls, then solve
diary('C:\tmp\matlab_log.txt');
addpath('D:\COMSOL60\Multiphysics\mli');

try
    mphstart('localhost', 2036);
catch ME
end

cd('C:\tmp');
disp('Loading Regenerator14_yunnan_single_rectangle.mph...');
model = mphload('Regenerator14_yunnan_single_rectangle.mph');

disp('Deactivating / removing unused coupling operators (aveop1, aveop2, etc.)...');
try model.cpl('aveop1').active(false); disp('aveop1 deactivated'); catch ME; disp(ME.message); end
try model.cpl('aveop2').active(false); disp('aveop2 deactivated'); catch ME; disp(ME.message); end
try model.cpl('intop1').active(false); catch; end

% Solver update
disp('Solving clean single rectangle model...');
try
    model.sol('sol1').runAll;
    disp('*** SOLVER COMPLETED SUCCESSFULLY ON PURE SINGLE RECTANGLE! ***');
catch ME
    disp(['Solver run error: ', ME.message]);
end

% Extract and verify results
disp('Extracting results...');
try
    d_T = mpheval(model, 'T');
    d_coke = mpheval(model, 'mass_frac_C');
    save('Regenerator14_yunnan_single_rectangle_res.mat', 'd_T', 'd_coke');
    disp('Saved single rectangle results to Regenerator14_yunnan_single_rectangle_res.mat!');
catch ME
    disp(['mpheval error: ', ME.message]);
end

mphsave(model, 'Regenerator14_yunnan_single_rectangle.mph');
disp('Model saved to Regenerator14_yunnan_single_rectangle.mph');

diary off;
exit;
