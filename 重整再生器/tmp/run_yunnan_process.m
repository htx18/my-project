% MATLAB script to inject real Yunnan process conditions and solve
diary('C:\tmp\matlab_log.txt');
addpath('D:\COMSOL60\Multiphysics\mli');

try
    mphstart('localhost', 2036);
catch ME
end

cd('C:\tmp');
disp('Loading Regenerator14_yunnan_solved.mph...');
model = mphload('Regenerator14_yunnan_solved.mph');

disp('Setting Yunnan real operating parameters...');
% 1. Catalyst mass circulation rate: ~1100 kg/h (scaling with 2.4 Mt/a capacity)
model.param.set('M_cat', '1100[kg/h]');

% 2. Inlet gas temperature: 476.9 degC (~750 K from 1220TIC12041)
model.param.set('T_gas_in1', '476.9[degC]');

% 3. Inlet oxygen mole fraction: 0.67% (from 1220AIC12003)
model.param.set('y_O2_in1', '0.0067');

% 4. Catalyst inlet temperature: 440 degC (~713 K)
model.param.set('T_solid_in', '440[degC]');

% 5. Catalyst initial coke mass fraction: ~3.8% (typical Yunnan feed)
model.param.set('w_coke_in', '0.038');

% 6. Regenerator operating pressure: ~0.35 MPa (from 1220PI12027: 0.25 MPaG + 0.1 MPa)
model.param.set('P_abs', '0.35[MPa]');

% 7. Scale gas flow: maintain Darcy face velocity compatible with new bed area
model.param.set('Q_gas_std', '18000[m^3/h]');

% Solver robust damping
try
    model.sol('sol1').feature('s1').set('damp', 'constant');
    model.sol('sol1').feature('s1').set('dampconst', 0.5);
    model.sol('sol1').feature('s1').set('maxiter', 150);
catch ME
end

disp('Running solver sol1 with Yunnan operating conditions...');
try
    model.sol('sol1').runAll;
    disp('Solver sol1 completed successfully!');
catch ME
    disp(['Solver error: ', ME.message]);
end

% Extract results
disp('Extracting T and coke mass fraction...');
try
    d_T = mpheval(model, 'T');
    d_coke = mpheval(model, 'mass_frac_C');
    save('Regenerator14_yunnan_process_res.mat', 'd_T', 'd_coke');
    disp('Successfully saved results to Regenerator14_yunnan_process_res.mat!');
catch ME
    disp(['mpheval error: ', ME.message]);
end

mphsave(model, 'Regenerator14_yunnan_process_solved.mph');
disp('Model saved to Regenerator14_yunnan_process_solved.mph');

diary off;
exit;
