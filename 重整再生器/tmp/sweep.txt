% MATLAB LiveLink single-bat 5-gradient parameter sweep script
diary('C:\tmp\matlab_log.txt');
addpath('D:\COMSOL60\Multiphysics\mli');

try
    mphstart('localhost', 2036);
    disp('Successfully connected to COMSOL Server on port 2036');
catch ME
    disp(['mphstart info: ', ME.message]);
end

cd('C:\tmp');

disp('Loading original Regenerator14.mph model...');
model = mphload('Regenerator14.mph');
disp('Model loaded successfully!');

% Revert to original baseline parameters and geometry
disp('Resetting parameters to original baseline (H1=1.41m, Ra1=0.25m, Ra2=0.55m)...');
try
    model.param.set('H_bed', '1.41[m]');
    model.param.set('H', '1.41[m]');
    model.param.set('H1', '1.41[m]');
    model.param.set('R_in', '0.25[m]');
    model.param.set('Ra1', '0.25[m]');
    model.param.set('R_out', '0.55[m]');
    model.param.set('Ra2', '0.55[m]');
    model.param.set('Ra3', '0.65[m]');
    model.param.set('Q_gas_std', '7769[m^3/h]');
    model.geom('geom1').feature('r1').set('size', {'Ra2-Ra1', 'H1'});
    model.geom('geom1').feature('r1').set('pos', {'Ra1', '0'});
    model.geom('geom1').run;
    model.mesh('mesh1').run;
    disp('Baseline geometry and mesh reset successfully!');
catch ME
    disp(['Reset error: ', ME.message]);
end

% 5-gradient parameter values for inlet oxygen volume fraction y_O2_in1
y_O2_list = [0.0040, 0.0050, 0.0060, 0.0070, 0.0080];
N = length(y_O2_list);

T_max_arr = zeros(1, N);
T_mean_arr = zeros(1, N);
T_min_arr = zeros(1, N);
decarbon_rate_arr = zeros(1, N);

w_coke_in = 0.0323; % 3.23%待生焦炭

disp('Starting 5-gradient parameter sweep for y_O2_in1 in a single MATLAB session...');

for i = 1:N
    val = y_O2_list(i);
    disp(['--- Sweep Iteration ', num2str(i), '/', num2str(N), ': y_O2_in1 = ', num2str(val*100), '% ---']);
    
    % Update parameter
    model.param.set('y_O2_in1', num2str(val));
    
    % Run solver
    try
        model.sol('sol1').runAll;
        disp(['Iteration ', num2str(i), ' solved successfully!']);
    catch ME
        disp(['Iteration ', num2str(i), ' solver error: ', ME.message]);
    end
    
    % Evaluate Temperature field
    try
        d_T = mpheval(model, 'T');
        T_vals = d_T.d1;
        T_max_arr(i) = max(T_vals) - 273.15; % degC
        T_min_arr(i) = min(T_vals) - 273.15; % degC
        T_mean_arr(i) = mean(T_vals) - 273.15; % degC
    catch ME
        disp(['Iteration ', num2str(i), ' T eval error: ', ME.message]);
    end
    
    % Evaluate Coke mass fraction
    try
        d_coke = mpheval(model, 'mass_frac_C');
        coke_vals = d_coke.d1;
        p_coords = d_coke.p;
        y_coords = p_coords(2, :);
        min_y = min(y_coords);
        bottom_mask = (y_coords <= (min_y + 0.05));
        w_coke_out_mean = mean(coke_vals(bottom_mask));
        decarbon_rate_arr(i) = ((w_coke_in - w_coke_out_mean) / w_coke_in) * 100;
    catch ME
        disp(['Iteration ', num2str(i), ' coke eval error: ', ME.message]);
    end
end

% Save sweep numerical results to .mat
save('Regenerator14_sweep_results.mat', 'y_O2_list', 'T_max_arr', 'T_mean_arr', 'T_min_arr', 'decarbon_rate_arr');
disp('Successfully saved Regenerator14_sweep_results.mat!');

% Plotting results
try
    hFig = figure('Visible', 'off');
    
    subplot(2, 1, 1);
    plot(y_O2_list * 100, T_max_arr, '-o', 'LineWidth', 2, 'Color', [0.85 0.325 0.098]);
    hold on;
    plot(y_O2_list * 100, T_mean_arr, '-s', 'LineWidth', 2, 'Color', [0 0.447 0.741]);
    grid on;
    xlabel('Inlet Oxygen Fraction y\_O2\_in1 (%)');
    ylabel('Temperature (\circC)');
    title('Hotspot Peak & Mean Bed Temperature vs Inlet Oxygen Fraction');
    legend({'Hotspot Peak Temp (T_{max})', 'Mean Bed Temp (T_{mean})'}, 'Location', 'northwest');
    
    subplot(2, 1, 2);
    plot(y_O2_list * 100, decarbon_rate_arr, '-^', 'LineWidth', 2, 'Color', [0.466 0.674 0.188]);
    grid on;
    xlabel('Inlet Oxygen Fraction y\_O2\_in1 (%)');
    ylabel('Decarbonization Rate (%)');
    title('Outlet Decarbonization Rate vs Inlet Oxygen Fraction');
    
    saveas(hFig, 'Regenerator14_sweep_plot.png');
    disp('Successfully generated and saved Regenerator14_sweep_plot.png!');
catch ME
    disp(['Plotting error: ', ME.message]);
end

disp('Single-bat 5-gradient parameter sweep completed successfully.');
diary off;
exit;
