% =========================================================================
% Step 3: Complete One-Pass Remodeling from Regenerator14.mph to Yunnan Cone
% Includes Material domain re-anchoring, Mesh map1 re-anchoring,
% 3rd-level LTNE subfeature re-anchoring, and height-dependent velocity.
% =========================================================================

diary('d:\资料-重整\学习资料\重整再生器\tmp\my_step3_complete_cone.log');
addpath('D:\COMSOL60\Multiphysics\mli');

try mphstart('localhost', 2036); catch; end

model = mphload('d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14.mph');

% --- 0. Inspect Materials in Base Model before Geometric Surgery ---
fprintf('=== [0] Inspecting Base Model Materials (model.material) ===\n');
mat_tags = model.material.tags;
bed_mats = {};
for i = 1:length(mat_tags)
    mt = char(mat_tags(i));
    mnode = model.material(mt);
    ments = [];
    try ments = mnode.selection.entities(2); catch; end
    fprintf('  [Material] %-10s | Label: %-25s | Active: %d | Domains: [%s]\n', ...
        mt, char(mnode.label), mnode.isActive, num2str(ments'));
    if any(ments == 4)
        bed_mats{end+1} = mt; %#ok<SAGROW>
    end
end

% --- 1. Configure Yunnan Geometry & DCS Process Parameters ---
fprintf('\n=== [1] Setting Yunnan Geometry & DCS Process Parameters ===\n');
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

% Height-dependent mass conservation velocity field u_solid_z(z)
model.variable('var1').set('R_in_local', 'R_in_bot + (R_in_top - R_in_bot)*(z/H_bed)');
model.variable('var1').set('A_cross_local', 'pi*(R_out^2 - R_in_local^2)');
model.variable('var1').set('u_solid_z', '-(M_cat) / (rho_b * A_cross_local)');

% --- 2. Deactivate Inter-Stage Coupling Operators & Mesh Copy ---
fprintf('\n=== [2] Deactivating Inter-Stage Operators & Mesh Copy ===\n');
for c = {'aveop1', 'aveop2', 'bndsim1', 'bndsim2', 'intop1'}
    try model.cpl(c{1}).active(false); catch; end
end
try model.mesh('mesh1').feature('copy1').active(false); catch; end
try model.mesh('mesh1').feature('edg1').active(false); catch; end

% --- 3. Geometric Surgery: Replace r1..r3/ls1..ls2 with Conical Polygon pol1 ---
fprintf('\n=== [3] Building Conical Trapezoid Polygon pol1 ===\n');
geom = model.geom('geom1');
for g = {'r2', 'r3', 'ls1', 'ls2', 'r1'}
    try geom.feature.remove(g{1}); catch; end
end
poly = geom.feature.create('pol1', 'Polygon');
poly.set('source', 'table');
poly.set('table', [0.75, 0.00; 1.25, 0.00; 1.25, 4.84; 1.00, 4.84]);
geom.run;
fprintf('Geometry built: NDomains = %d, NBoundaries = %d\n', geom.getNDomains, geom.getNBoundaries);

% --- 4. Re-anchor Materials to New Domain [1] ---
fprintf('\n=== [4] Re-anchoring Bed Materials to Domain [1] ===\n');
for i = 1:length(bed_mats)
    mt = bed_mats{i};
    ents_before = model.material(mt).selection.entities(2);
    model.material(mt).selection.set([1]);
    ents_after = model.material(mt).selection.entities(2);
    fprintf('  Material %-10s: before=[%s] -> after=[%s]\n', mt, num2str(ents_before'), num2str(ents_after'));
end

% --- 5. Re-anchor Physics Domains, Boundaries & 3rd-Level LTNE Subfeatures ---
fprintf('\n=== [5] Re-anchoring Physics Domains, Boundaries & 3rd-Level LTNE Subfeatures ===\n');
% Boundary 1: inner conical wall (r: 0.75->1.00, z: 0->4.84) -> Gas Outlet
% Boundary 2: bottom annulus (z=0, r: 0.75->1.25)            -> Catalyst Outlet
% Boundary 3: top annulus (z=4.84, r: 1.00->1.25)            -> Catalyst Inlet
% Boundary 4: outer cylindrical wall (r=1.25, z: 0->4.84)    -> Gas Inlet

% 5.1 Darcy's Law (dl)
model.physics('dl').selection.set([1]);
model.physics('dl').feature('inl2').active(false);
model.physics('dl').feature('out1').active(false);
model.physics('dl').feature('inl1').selection.set([4]);
model.physics('dl').feature('out2').active(true);
model.physics('dl').feature('out2').set('p0', '0[Pa]');
model.physics('dl').feature('out2').selection.set([1]);

% 5.2 Gas Species Transport (tds)
model.physics('tds').selection.set([1]);
model.physics('tds').feature('reac1').selection.set([1]);
model.physics('tds').feature('in2').active(false);
model.physics('tds').feature('pc1').active(false);
model.physics('tds').feature('in1').selection.set([4]);
model.physics('tds').feature('out1').selection.set([1]);

% 5.3 Solid Catalyst Transport (tds2)
model.physics('tds2').selection.set([1]);
model.physics('tds2').feature('reac1').selection.set([1]);
model.physics('tds2').feature('pc1').active(false);
model.physics('tds2').feature('in1').selection.set([3]);
model.physics('tds2').feature('out1').selection.set([2]);
model.physics('tds2').feature('cdm1').set('u', {'0', '0', 'u_solid_z'});

% 5.4 Porous Media Heat Transfer (ht - LTNE)
model.physics('ht').selection.set([1]);
model.physics('ht').feature('pc1').active(false);
model.physics('ht').feature('pc2').active(false);

fl1 = model.physics('ht').feature('porous1').feature('fluid1');
pm1 = model.physics('ht').feature('porous1').feature('pm1');
fl1.feature('ifl2').active(false);
fl1.feature('ifl1').selection.set([4]);
fl1.feature('ofl1').selection.set([1]);
try pm1.feature('hs1').selection.set([1]); catch; end
pm1.feature('temp1').selection.set([3]);

% --- 6. Re-anchor Mapped Mesh (mesh1.map1) & Clean Stale PlotGroups ---
fprintf('\n=== [6] Re-anchoring Mesh map1 to Domain [1] & Cleaning Stale PlotGroups ===\n');
model.mesh('mesh1').feature('map1').selection.set([1]);
model.mesh('mesh1').run;
fprintf('Mapped mesh built successfully! Num elements = %d\n', model.mesh('mesh1').getNumElem);

pg_tags = model.result.tags;
for i = 1:length(pg_tags)
    try model.result.remove(char(pg_tags(i))); catch; end
end

% --- 7. Solve & Extract Physical Field Metrics ---
fprintf('\n=== [7] Solving Yunnan Conical Model ===\n');
model.sol('sol1').clearSolution;
model.sol('sol1').feature('s1').feature('se1').set('maxsegiter', 200);
model.sol('sol1').feature('s1').feature('se1').feature('ssDef').set('subdamp', 0.8);

tic;
model.sol('sol1').runAll;
t_solve = toc;
u_vec = model.sol('sol1').getU;
fprintf('*** SOLVER CONVERGED SUCCESSFULLY IN %.2f SECONDS! DOFs = %d ***\n', t_solve, length(u_vec));

d_T = mpheval(model, 'T');
d_Ts = mpheval(model, 'ht.porous.pm.T');
d_Tf = mpheval(model, 'ht.porous.fluid.T');
d_coke = mpheval(model, 'mass_frac_C');
d_O2 = mpheval(model, 'c_O2');
d_p = mpheval(model, 'p');
d_uz = mpheval(model, 'u_solid_z');

fprintf('\n=== [8] PHYSICAL INTEGRITY & SELF-CONSISTENCY REPORT ===\n');
fprintf('  - Solution Points      : %d\n', length(d_T.d1));
fprintf('  - DOFs (length getU)   : %d\n', length(u_vec));
fprintf('  - Fluid Temp T_f       : %.2f K ~ %.2f K (%.2f C ~ %.2f C)\n', ...
    min(d_Tf.d1), max(d_Tf.d1), min(d_Tf.d1)-273.15, max(d_Tf.d1)-273.15);
fprintf('  - Solid Temp T_s       : %.2f K ~ %.2f K (%.2f C ~ %.2f C)\n', ...
    min(d_Ts.d1), max(d_Ts.d1), min(d_Ts.d1)-273.15, max(d_Ts.d1)-273.15);
fprintf('  - Coke Mass Fraction   : %.6f ~ %.6f (Inlet: 0.0380)\n', min(d_coke.d1), max(d_coke.d1));
fprintf('  - O2 Concentration     : %.4f ~ %.4f mol/m^3\n', min(d_O2.d1), max(d_O2.d1));
fprintf('  - Gauge Pressure p     : %.2f Pa ~ %.2f Pa (Delta P = %.2f Pa)\n', ...
    min(d_p.d1), max(d_p.d1), max(d_p.d1)-min(d_p.d1));
fprintf('  - Solid Velocity u_z   : %.6e ~ %.6e m/s\n', min(d_uz.d1), max(d_uz.d1));

out_mph = 'd:\资料-重整\学习资料\重整再生器\tmp\my_yunnan_cone_final.mph';
out_mat = 'd:\资料-重整\学习资料\重整再生器\tmp\my_yunnan_cone_final_res.mat';
mphsave(model, out_mph);
save(out_mat, 'd_T', 'd_Ts', 'd_Tf', 'd_coke', 'd_O2', 'd_p', 'd_uz', 't_solve');
fprintf('Saved final model to: %s\n', out_mph);

diary off;
exit;
