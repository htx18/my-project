% Script to cleanly decouple and deactivate stage 2 features, then solve pure single stage
diary('C:\tmp\matlab_log.txt');
addpath('D:\COMSOL60\Multiphysics\mli');

try
    mphstart('localhost', 2036);
catch ME
end

cd('C:\tmp');
disp('Loading Regenerator14_yunnan_process_solved.mph...');
model = mphload('Regenerator14_yunnan_process_solved.mph');

disp('1. Decoupling physics boundary conditions...');
% In dl: out2 references bndsim1(p). In pure single-stage,一段出口(边界9, r=0.25)应为独立压力出口
try
    % Check out1 and out2
    model.physics('dl').feature('out2').set('p0', '0[Pa]');
    disp('dl.out2 set to independent p0=0');
catch ME
    disp(['dl note: ', ME.message]);
end

% In dl: deactivate stage 2 inlet inl2
try
    model.physics('dl').feature('inl2').active(false);
    disp('dl.inl2 deactivated');
catch ME
end

% In tds: in2 references aveop2. In single stage, stage 2 inflow is not needed
try
    model.physics('tds').feature('in2').active(false);
    disp('tds.in2 deactivated');
catch ME
end

% In tds & tds2: deactivate periodic conditions between stages
try
    model.physics('tds').feature('pc1').active(false);
    model.physics('tds2').feature('pc1').active(false);
    disp('tds.pc1 and tds2.pc1 deactivated');
catch ME
end

% In ht: deactivate periodic heat pc1 & pc2
try
    model.physics('ht').feature('pc1').active(false);
    model.physics('ht').feature('pc2').active(false);
    disp('ht.pc1 and ht.pc2 deactivated');
catch ME
end

disp('2. Deactivating coupling operators...');
try
    model.cpl('bndsim1').active(false);
    model.cpl('bndsim2').active(false);
    disp('bndsim1 & bndsim2 deactivated');
catch ME
end

disp('3. Deactivating mesh copy feature copy1...');
try
    model.mesh('mesh1').feature('copy1').active(false);
    disp('mesh copy1 deactivated');
catch ME
end

disp('4. Re-running mesh...');
try
    model.mesh('mesh1').run;
    disp('Mesh regenerated successfully!');
catch ME
    disp(['Mesh run error: ', ME.message]);
end

disp('5. Running solver sol1 on decoupled model...');
try
    model.sol('sol1').runAll;
    disp('Solver sol1 completed successfully on decoupled model!');
catch ME
    disp(['Solver run error: ', ME.message]);
end

% Extract and verify results
disp('Extracting results...');
try
    d_T = mpheval(model, 'T');
    d_coke = mpheval(model, 'mass_frac_C');
    save('Regenerator14_yunnan_clean_stage1_res.mat', 'd_T', 'd_coke');
    disp('Saved decoupled results to Regenerator14_yunnan_clean_stage1_res.mat!');
catch ME
    disp(['mpheval error: ', ME.message]);
end

mphsave(model, 'Regenerator14_yunnan_clean_stage1.mph');
disp('Saved pure single-stage decoupled model to Regenerator14_yunnan_clean_stage1.mph');

diary off;
exit;
