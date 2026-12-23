% MATLAB script to compare and plot Cylinder vs Cone simulation results
diary('C:\tmp\matlab_log.txt');

cd('C:\tmp');
disp('Loading saved simulation results...');

% 1. Load results from Cylinder and Cone models
cyl = load('Regenerator14_yunnan_single_rectangle_res.mat');
cone = load('Regenerator14_yunnan_cone_res.mat');

% Cylinder data
T_cyl = cyl.d_T.d1 - 273.15;
coke_cyl = cyl.d_coke.d1 * 100; % wt%
z_cyl = cyl.d_coke.p(2, :);
r_cyl = cyl.d_coke.p(1, :);

% Cone data
T_cone = cone.d_T.d1 - 273.15;
coke_cone = cone.d_coke.d1 * 100; % wt%
uz_cone = abs(cone.d_uz.d1) * 1000; % mm/s
z_cone = cone.d_coke.p(2, :);
r_cone = cone.d_coke.p(1, :);

% 2. Discretize along height (z from 0 to 4.84m) to calculate slice statistics
z_grid = linspace(0, 4.84, 50);
dz = (z_grid(2) - z_grid(1)) / 2;

N = length(z_grid);
coke_cyl_mean = zeros(1, N);
T_cyl_mean    = zeros(1, N);
T_cyl_max     = zeros(1, N);

coke_cone_mean = zeros(1, N);
T_cone_mean    = zeros(1, N);
T_cone_max     = zeros(1, N);
uz_cone_mean   = zeros(1, N);

for i = 1:N
    zc = z_grid(i);
    
    % Cylinder slices
    idx_cyl = abs(z_cyl - zc) <= dz;
    if any(idx_cyl)
        coke_cyl_mean(i) = mean(coke_cyl(idx_cyl));
        T_cyl_mean(i)    = mean(T_cyl(idx_cyl));
        T_cyl_max(i)     = max(T_cyl(idx_cyl));
    end
    
    % Cone slices
    idx_cone = abs(z_cone - zc) <= dz;
    if any(idx_cone)
        coke_cone_mean(i) = mean(coke_cone(idx_cone));
        T_cone_mean(i)    = mean(T_cone(idx_cone));
        T_cone_max(i)     = max(T_cone(idx_cone));
        uz_cone_mean(i)   = mean(uz_cone(idx_cone));
    end
end

% 3. Plot comprehensive comparison figure (3 subplots)
hFig = figure('Position', [100, 100, 1100, 850], 'Visible', 'off');

% Subplot 1: Axial Coke Profile
subplot(2, 2, 1);
plot(coke_cyl_mean, z_grid, 'b--', 'LineWidth', 2); hold on;
plot(coke_cone_mean, z_grid, 'r-', 'LineWidth', 2);
grid on; box on;
xlabel('Coke Mass Fraction (wt%)', 'FontSize', 11);
ylabel('Axial Bed Height z (m)', 'FontSize', 11);
title('(a) Coke Decarbonization Profile', 'FontSize', 12, 'FontWeight', 'bold');
legend('Equal-Cylinder (r1)', 'Conical Screen (Tapered)', 'Location', 'northeast');

% Subplot 2: Axial Temperature Profile (Mean & Hotspot Peak)
subplot(2, 2, 2);
plot(T_cyl_mean, z_grid, 'b--', 'LineWidth', 1.5); hold on;
plot(T_cyl_max, z_grid, 'b:', 'LineWidth', 2);
plot(T_cone_mean, z_grid, 'r-', 'LineWidth', 1.5);
plot(T_cone_max, z_grid, 'r-', 'LineWidth', 2);
grid on; box on;
xlabel('Temperature (\circC)', 'FontSize', 11);
ylabel('Axial Bed Height z (m)', 'FontSize', 11);
title('(b) Bed Temperature & Hotspot Tracking', 'FontSize', 12, 'FontWeight', 'bold');
legend('Cyl Mean T', 'Cyl Peak T', 'Cone Mean T', 'Cone Peak T', 'Location', 'southeast');

% Subplot 3: Solid Velocity Adaptation (Cone vs Cyl)
subplot(2, 2, 3);
uz_cyl_const = 0.231 * ones(1, N); % nominal cylinder velocity ~0.231 mm/s
plot(uz_cyl_const, z_grid, 'k--', 'LineWidth', 1.8); hold on;
plot(uz_cone_mean, z_grid, 'm-', 'LineWidth', 2);
grid on; box on;
xlabel('Downward Solid Velocity (mm/s)', 'FontSize', 11);
ylabel('Axial Bed Height z (m)', 'FontSize', 11);
title('(c) Solid Flow Velocity (Continuity)', 'FontSize', 12, 'FontWeight', 'bold');
legend('Cylinder (Constant)', 'Conical (Continuity u_z(z))', 'Location', 'northwest');

% Subplot 4: Gas Penetration Bed Thickness
subplot(2, 2, 4);
thick_cyl = 0.25 * 100 * ones(1, N);
r_in_z = 0.75 + (1.00 - 0.75) * (z_grid / 4.84);
thick_cone = (1.25 - r_in_z) * 100;
plot(thick_cyl, z_grid, 'k--', 'LineWidth', 1.8); hold on;
plot(thick_cone, z_grid, 'Color', [0 0.5 0], 'LineWidth', 2);
grid on; box on;
xlabel('Bed Radial Thickness (cm)', 'FontSize', 11);
ylabel('Axial Bed Height z (m)', 'FontSize', 11);
title('(d) Gas Penetration Path Length', 'FontSize', 12, 'FontWeight', 'bold');
legend('Cylinder (Fixed 25cm)', 'Conical Screen (25 -> 50cm)', 'Location', 'northeast');

% Save Figure
disp('Saving comparison chart...');
saveas(hFig, 'C:\tmp\Yunnan_Cylinder_vs_Cone_Comparison.png');
disp('Successfully saved figure to C:\tmp\Yunnan_Cylinder_vs_Cone_Comparison.png');

diary off;
exit;
