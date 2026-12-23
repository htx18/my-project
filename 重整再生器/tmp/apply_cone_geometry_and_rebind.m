function bndMap = apply_cone_geometry_and_rebind(model, geomParams)
% APPLY_CONE_GEOMETRY_AND_REBIND Replaces two-stage rectangular geometry with a
% single-stage conical frustum (Polygon) and executes 4-layer explicit re-anchoring.
%   bndMap = apply_cone_geometry_and_rebind(model, geomParams)
%   geomParams fields: H_bed, R_out, R_in_top, R_in_bot (in meters).

if nargin < 2 || isempty(geomParams)
    geomParams = struct('H_bed', 4.84, 'R_out', 1.25, 'R_in_top', 1.00, 'R_in_bot', 0.75);
end

H_bed    = geomParams.H_bed;
R_out    = geomParams.R_out;
R_in_top = geomParams.R_in_top;
R_in_bot = geomParams.R_in_bot;

% 1. Write geometric parameters to model.param
model.param.set('H_bed',    sprintf('%.4f[m]', H_bed));
model.param.set('H1',       sprintf('%.4f[m]', H_bed));
model.param.set('R_out',    sprintf('%.4f[m]', R_out));
model.param.set('Ra2',      sprintf('%.4f[m]', R_out));
model.param.set('R_in',     sprintf('%.4f[m]', R_in_top));
model.param.set('Ra1',      sprintf('%.4f[m]', R_in_top));
model.param.set('R_in_top', sprintf('%.4f[m]', R_in_top));
model.param.set('R_in_bot', sprintf('%.4f[m]', R_in_bot));

% 2. Deactivate inter-stage coupling operators & mesh copy/edge before deleting entities
for c = {'aveop1', 'aveop2', 'bndsim1', 'bndsim2', 'intop1'}
    try model.cpl(c{1}).active(false); catch; end
end
try model.mesh('mesh1').feature('copy1').active(false); catch; end
try model.mesh('mesh1').feature('edg1').active(false); catch; end

% 3. Remove legacy rectangles/lines and build Polygon pol1
geom = model.geom('geom1');
for g = {'r2', 'r3', 'ls1', 'ls2', 'r1', 'pol1'}
    try geom.feature.remove(g{1}); catch; end
end
poly = geom.feature.create('pol1', 'Polygon');
poly.set('source', 'table');
poly.set('table', [R_in_bot, 0.0; R_out, 0.0; R_out, H_bed; R_in_top, H_bed]);
geom.run;

% 4. Automatically identify the 4 boundary IDs by spatial coordinate boxes
bndMap = struct('gas_out', 1, 'cat_out', 2, 'cat_in', 3, 'gas_in', 4);
nb = geom.getNBoundaries;
for b = 1:nb
    coords = mphgetcoords(model, 'geom1', 'boundary', b);
    r_min = min(coords(1,:)); r_max = max(coords(1,:));
    z_min = min(coords(2,:)); z_max = max(coords(2,:));
    if abs(z_max - z_min) < 1e-4 && abs(z_min - 0.0) < 1e-3
        bndMap.cat_out = b; % Bottom horizontal annulus (z = 0)
    elseif abs(z_max - z_min) < 1e-4 && abs(z_min - H_bed) < 1e-3
        bndMap.cat_in  = b; % Top horizontal annulus (z = H_bed)
    elseif abs(r_max - r_min) < 1e-4 && abs(r_min - R_out) < 1e-3
        bndMap.gas_in  = b; % Outer cylindrical screen (r = R_out)
    else
        bndMap.gas_out = b; % Inner conical screen (r: R_in_bot -> R_in_top)
    end
end
fprintf('[REBIND] Auto-detected boundaries: gas_out=%d, cat_out=%d, cat_in=%d, gas_in=%d\n', ...
    bndMap.gas_out, bndMap.cat_out, bndMap.cat_in, bndMap.gas_in);

% 5. Four-Layer Explicit Re-anchoring
% Layer 1: Porous Material (pmat2)
try model.material('pmat2').selection.set([1]); catch; end

% Layer 2: Parent Physics & 2nd-Level Reaction/Porous Features
model.physics('dl').selection.set([1]);
model.physics('dl').feature('inl2').active(false);
model.physics('dl').feature('out1').active(false);
model.physics('dl').feature('inl1').selection.set([bndMap.gas_in]);
model.physics('dl').feature('out2').active(true);
model.physics('dl').feature('out2').set('p0', '0[Pa]');
model.physics('dl').feature('out2').selection.set([bndMap.gas_out]);

model.physics('tds').selection.set([1]);
model.physics('tds').feature('reac1').selection.set([1]);
model.physics('tds').feature('in2').active(false);
model.physics('tds').feature('pc1').active(false);
model.physics('tds').feature('in1').selection.set([bndMap.gas_in]);
model.physics('tds').feature('out1').selection.set([bndMap.gas_out]);

model.physics('tds2').selection.set([1]);
model.physics('tds2').feature('reac1').selection.set([1]);
model.physics('tds2').feature('pc1').active(false);
model.physics('tds2').feature('in1').selection.set([bndMap.cat_in]);
model.physics('tds2').feature('out1').selection.set([bndMap.cat_out]);

model.physics('ht').selection.set([1]);
try model.physics('ht').feature('porous1').selection.set([1]); catch; end
model.physics('ht').feature('pc1').active(false);
model.physics('ht').feature('pc2').active(false);

% Layer 3: 3rd-Level LTNE Subfeatures under ht.porous1
fl1 = model.physics('ht').feature('porous1').feature('fluid1');
pm1 = model.physics('ht').feature('porous1').feature('pm1');
fl1.feature('ifl2').active(false);
fl1.feature('ifl1').selection.set([bndMap.gas_in]);
fl1.feature('ofl1').selection.set([bndMap.gas_out]);
try pm1.feature('hs1').selection.set([1]); catch; end
pm1.feature('temp1').selection.set([bndMap.cat_in]);

% Layer 4: Mapped Mesh (mesh1.map1)
model.mesh('mesh1').feature('map1').selection.set([1]);

% Clean stale PlotGroups referencing deleted entities
pg_tags = model.result.tags;
for i = 1:length(pg_tags)
    try model.result.remove(char(pg_tags(i))); catch; end
end
fprintf('[REBIND] Four-layer explicit re-anchoring and stale PlotGroup cleanup completed.\n');
end
