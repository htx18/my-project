% =========================================================================
% Step 2: Test & Diagnose Direct Remodeling from Regenerator14.mph to Cone
% Purpose: Observe exact behavior of mesh1 (map1/edg1), 3rd-level ht.porous1
%          subfeatures, and solver DOFs when replacing r1..r3 with pol1.
% =========================================================================

diary('d:\资料-重整\学习资料\重整再生器\tmp\my_step2_diagnose.log');
addpath('D:\COMSOL60\Multiphysics\mli');

try mphstart('localhost', 2036); catch; end

model = mphload('d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14.mph');

% 1. Set Yunnan parameters & height-dependent velocity
model.param.set('H_bed', '4.84[m]');
model.param.set('H1', '4.84[m]');
model.param.set('R_out', '1.25[m]');
model.param.set('Ra2', '1.25[m]');
model.param.set('R_in', '1.00[m]');
model.param.set('Ra1', '1.00[m]');
model.param.set('R_in_top', '1.00[m]');
model.param.set('R_in_bot', '0.75[m]');

model.param.set('M_cat', '1100[kg/h]');
model.param.set('Q_gas_std', '18000[m^3/h]');
model.param.set('T_gas_in1', '476.9[degC]');
model.param.set('y_O2_in1', '0.0067');
model.param.set('T_solid_in', '440[degC]');
model.param.set('w_coke_in', '0.038');
model.param.set('P_abs', '0.35[MPa]');

model.variable('var1').set('R_in_local', 'R_in_bot + (R_in_top - R_in_bot)*(z/H_bed)');
model.variable('var1').set('A_cross_local', 'pi*(R_out^2 - R_in_local^2)');
model.variable('var1').set('u_solid_z', '-(M_cat) / (rho_b * A_cross_local)');

% 2. Deactivate coupling operators & mesh copy
for c = {'aveop1', 'aveop2', 'bndsim1', 'bndsim2', 'intop1'}
    try model.cpl(c{1}).active(false); catch; end
end
try model.mesh('mesh1').feature('copy1').active(false); catch; end
try model.mesh('mesh1').feature('edg1').active(false); catch; end

% 3. Replace geometry with conical trapezoid pol1
geom = model.geom('geom1');
for g = {'r2', 'r3', 'ls1', 'ls2', 'r1'}
    try geom.feature.remove(g{1}); catch; end
end
poly = geom.feature.create('pol1', 'Polygon');
poly.set('source', 'table');
poly.set('table', [0.75, 0.00; 1.25, 0.00; 1.25, 4.84; 1.00, 4.84]);
geom.run;

fprintf('After geom.run: NDomains = %d, NBoundaries = %d\n', geom.getNDomains, geom.getNBoundaries);
for b = 1:geom.getNBoundaries
    coords = mphgetcoords(model, 'geom1', 'boundary', b);
    fprintf('  Boundary %d: r=[%.2f, %.2f], z=[%.2f, %.2f]\n', ...
        b, min(coords(1,:)), max(coords(1,:)), min(coords(2,:)), max(coords(2,:)));
end

% 4. Check what happened to mesh1.map1 selection after removing r1..r3!
map_ents_before = model.mesh('mesh1').feature('map1').selection.entities(2);
fprintf('mesh1.map1 entities right after geom.run (before explicit set): [%s]\n', num2str(map_ents_before'));
model.mesh('mesh1').feature('map1').selection.set([1]);
map_ents_after = model.mesh('mesh1').feature('map1').selection.entities(2);
fprintf('mesh1.map1 entities after explicit set([1]): [%s]\n', num2str(map_ents_after'));

% 5. Rewire physics domains & boundaries (including 3rd-level ht.porous1 subfeatures!)
model.physics('dl').selection.set([1]);
model.physics('dl').feature('inl2').active(false);
model.physics('dl').feature('out1').active(false);
model.physics('dl').feature('inl1').selection.set([4]);
model.physics('dl').feature('out2').active(true);
model.physics('dl').feature('out2').set('p0', '0[Pa]');
model.physics('dl').feature('out2').selection.set([1]);

model.physics('tds').selection.set([1]);
model.physics('tds').feature('reac1').selection.set([1]);
model.physics('tds').feature('in2').active(false);
model.physics('tds').feature('pc1').active(false);
model.physics('tds').feature('in1').selection.set([4]);
model.physics('tds').feature('out1').selection.set([1]);

model.physics('tds2').selection.set([1]);
model.physics('tds2').feature('reac1').selection.set([1]);
model.physics('tds2').feature('pc1').active(false);
model.physics('tds2').feature('in1').selection.set([3]);
model.physics('tds2').feature('out1').selection.set([2]);
model.physics('tds2').feature('cdm1').set('u', {'0', '0', 'u_solid_z'});

model.physics('ht').selection.set([1]);
model.physics('ht').feature('pc1').active(false);
model.physics('ht').feature('pc2').active(false);

% Check & rewire 3rd-level subfeatures of ht.porous1!
fl1 = model.physics('ht').feature('porous1').feature('fluid1');
pm1 = model.physics('ht').feature('porous1').feature('pm1');

fprintf('Before explicit set on ht.porous1 3rd-level subfeatures:\n');
fprintf('  fluid1.ifl1: [%s]\n', num2str(fl1.feature('ifl1').selection.entities(1)'));
fprintf('  fluid1.ofl1: [%s]\n', num2str(fl1.feature('ofl1').selection.entities(1)'));
fprintf('  pm1.hs1    : [%s]\n', num2str(pm1.feature('hs1').selection.entities(2)'));
fprintf('  pm1.temp1  : [%s]\n', num2str(pm1.feature('temp1').selection.entities(1)'));

fl1.feature('ifl2').active(false);
fl1.feature('ifl1').selection.set([4]);
fl1.feature('ofl1').selection.set([1]);
try pm1.feature('hs1').selection.set([1]); catch ME; fprintf('pm1.hs1 set note: %s\n', ME.message); end
pm1.feature('temp1').selection.set([3]);

fprintf('After explicit set on ht.porous1 3rd-level subfeatures:\n');
fprintf('  fluid1.ifl1: [%s]\n', num2str(fl1.feature('ifl1').selection.entities(1)'));
fprintf('  fluid1.ofl1: [%s]\n', num2str(fl1.feature('ofl1').selection.entities(1)'));
fprintf('  pm1.hs1    : [%s]\n', num2str(pm1.feature('hs1').selection.entities(2)'));
fprintf('  pm1.temp1  : [%s]\n', num2str(pm1.feature('temp1').selection.entities(1)'));

% Remove stale plot groups
pg_tags = model.result.tags;
for i = 1:length(pg_tags)
    try model.result.remove(char(pg_tags(i))); catch; end
end

% 6. Build mesh and check element count
model.mesh('mesh1').run;
fprintf('Mesh built! Num elements = %d\n', model.mesh('mesh1').getNumElem);

% 7. Solve and check DOFs & fields
model.sol('sol1').feature('s1').feature('se1').set('maxsegiter', 200);
model.sol('sol1').feature('s1').feature('se1').feature('ssDef').set('subdamp', 0.8);

tic;
model.sol('sol1').runAll;
t_solve = toc;
u_vec = model.sol('sol1').getU;
fprintf('Solve finished in %.2f s! length(u_vec) = %d\n', t_solve, length(u_vec));

d_T = mpheval(model, 'T');
d_coke = mpheval(model, 'mass_frac_C');
d_uz = mpheval(model, 'u_solid_z');
fprintf('T range: %.2f K ~ %.2f K (%.2f C ~ %.2f C)\n', ...
    min(d_T.d1), max(d_T.d1), min(d_T.d1)-273.15, max(d_T.d1)-273.15);
fprintf('Coke range: %.6f ~ %.6f\n', min(d_coke.d1), max(d_coke.d1));
fprintf('u_solid_z range: %.6e ~ %.6e m/s\n', min(d_uz.d1), max(d_uz.d1));

diary off;
exit;
