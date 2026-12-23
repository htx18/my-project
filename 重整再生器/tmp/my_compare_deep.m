% my_compare_deep.m
addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart(2036); catch; end

workDir = 'D:\资料-重整\学习资料\重整再生器\tmp';
m1 = mphload(fullfile(workDir, 'my_yunnan_cone_final.mph'), 'M1');
m2 = mphload(fullfile(workDir, 'Regenerator14_yunnan_cone_solved.mph'), 'M2');

u1 = m1.sol('sol1').getU;
u2 = m2.sol('sol1').getU;
fprintf('length(u1)=%d, length(u2)=%d\n', length(u1), length(u2));
fprintf('max(abs(u1 - u2)) = %.12e\n', max(abs(u1 - u2)));
fprintf('norm(u1 - u2) / norm(u2) = %.12e\n', norm(u1 - u2) / norm(u2));

% Compare all evaluated fields
fields = {'T', 'ht.porous.pm.T', 'ht.porous.fluid.T', 'c_O2', 'c_C', 'mass_frac_C', 'p', 'u_solid_z', 'dl.U'};
for i = 1:length(fields)
    f = fields{i};
    d1 = mpheval(m1, f);
    d2 = mpheval(m2, f);
    diff_max = max(abs(d1.d1 - d2.d1));
    fprintf('Field %-18s | M1: [%.6g, %.6g] | M2: [%.6g, %.6g] | max_diff = %.6e\n', ...
        f, min(d1.d1), max(d1.d1), min(d2.d1), max(d2.d1), diff_max);
end

% Check PlotGroups count
fprintf('PlotGroups count: M1 = %d, M2 = %d\n', length(m1.result.tags), length(m2.result.tags));

% Check ht subfeatures and velocity settings in ht
fprintf('\n--- Checking ht properties ---\n');
p1_pm1 = m1.physics('ht').feature('porous1').feature('pm1');
props = p1_pm1.properties;
for i = 1:length(props)
    pr = char(props(i));
    try
        v1 = char(p1_pm1.getString(pr));
        v2 = char(m2.physics('ht').feature('porous1').feature('pm1').getString(pr));
        fprintf('  ht.porous1.pm1.%s : M1="%s" | M2="%s"\n', pr, v1, v2);
    catch
    end
end
p1_por = m1.physics('ht').feature('porous1');
props = p1_por.properties;
for i = 1:length(props)
    pr = char(props(i));
    try
        v1 = char(p1_por.getString(pr));
        v2 = char(m2.physics('ht').feature('porous1').getString(pr));
        fprintf('  ht.porous1.%s : M1="%s" | M2="%s"\n', pr, v1, v2);
    catch
    end
end
