%% =====================================================================
%  build_and_solve_yunnan.m
%  Qilu two-stage rectangular moving bed  (Regenerator14.mph)
%      ->  Yunnan single-stage inner-cone (truncated cone) regenerator
%
%  One-shot pipeline: params/vars -> geometry surgery -> 4-layer explicit
%  re-anchoring -> sparse mapped mesh -> single runAll -> 5 verification
%  gates -> 2x3 field montage -> clean archive (.mph)
%
%  Strategy I (one-pass direct surgery), per SKILL.md Stage 0..4.
%  Workspace root = directory of this file (unique workspace).
%% =====================================================================
import com.comsol.model.*
import com.comsol.model.util.*

tStartAll = tic;
addpath('D:\COMSOL60\Multiphysics\mli');

thisDir = fileparts(mfilename('fullpath'));
logFile = fullfile(thisDir, 'build_and_solve_log.txt');
if exist(logFile, 'file'); delete(logFile); end
diary(logFile); diary on;

fprintf('===== YUNNAN CONE REBUILD  %s =====\n', datestr(now));

% ---- Stage-0 : server handshake + model load with cold-restart guard ---
% comsolmphserver runs in single-client mode: it tears itself down when the
% previous client disconnects, so the port may look open while the process is
% already dying.  Verify by actually loading the model, and on failure kill +
% cold-restart the server before retrying.
srv = 'D:\COMSOL60\Multiphysics\bin\win64\comsolmphserver.exe';
killCmd  = ['powershell -NoProfile -Command "Stop-Process -Name ''*comsolmphserver*'' ' ...
            '-Force -ErrorAction SilentlyContinue"'];
startCmd = sprintf(['powershell -NoProfile -Command "if (-not (Get-NetTCPConnection ' ...
                    '-LocalPort 2036 -ErrorAction SilentlyContinue)) { Start-Process ' ...
                    '-FilePath ''%s'' -ArgumentList ''-port 2036 -silent'' -WindowStyle Hidden }"'], srv);
connected = false;
model = [];
for attempt = 1:4
    if attempt > 1
        system(killCmd);  pause(2);
    end
    system(startCmd);     pause(3);
    try
        mphstart(2036);
        model = mphload('Regenerator14.mph');
        connected = true;
        fprintf('[SOP] COMSOL server handshake + model load OK (attempt %d)\n', attempt);
        break;
    catch err
        fprintf('[SOP] attempt %d failed: %s\n', attempt, err.message);
    end
end
if ~connected
    error('COMSOL server handshake / model load failed on port 2036');
end

% ---------- target geometry / process constants (single source) -------
H_bed      = 4.84;    % [m]
R_out      = 1.25;    % [m]
R_in_top   = 1.00;    % [m]
R_in_bot   = 0.75;    % [m]
M_cat_kgh  = 1100;    % [kg/h]
T_solid_C  = 440;     % [degC]
w_coke_in  = 0.038;   % [1]
Q_gas_std  = 18000;   % [m3/h] @ 1 atm, 293.15 K
T_gas_C    = 476.9;   % [degC]
y_O2_in    = 0.0067;  % [1]
P_abs_MPa  = 0.35;    % [MPa] absolute

%% =====================  A. GLOBAL PARAMETERS  ========================
fprintf('\n[A] parameter injection\n');
setParam(model,'H_bed',       sprintf('%g[m]',H_bed),     'Bed height');
setParam(model,'H1',          sprintf('%g[m]',H_bed),     'Bed height (legacy alias)');
setParam(model,'R_out',       sprintf('%g[m]',R_out),     'Outer screen radius');
setParam(model,'Ra2',         sprintf('%g[m]',R_out),     'Outer screen radius (legacy alias)');
setParam(model,'Ra3',         sprintf('%g[m]',R_out+0.1), 'Outer shell radius');
setParam(model,'R_in',        sprintf('%g[m]',R_in_top),  'Inner cone radius at top');
setParam(model,'Ra1',         sprintf('%g[m]',R_in_bot),  'Inner cone radius at bottom (legacy alias)');
setParam(model,'R_in_top',    sprintf('%g[m]',R_in_top),  'Inner cone radius at top');
setParam(model,'R_in_bot',    sprintf('%g[m]',R_in_bot),  'Inner cone radius at bottom');
setParam(model,'M_cat',       sprintf('%g[kg/h]',M_cat_kgh), 'Catalyst circulation rate');
setParam(model,'T_solid_in',  sprintf('%g[degC]',T_solid_C), 'Spent catalyst inlet temperature');
setParam(model,'w_coke_in',   sprintf('%g',w_coke_in),   'Spent catalyst coke mass fraction');
setParam(model,'Q_gas_std',   sprintf('%g[m^3/h]',Q_gas_std), 'Main combustion air (std)');
setParam(model,'T_gas_in1',   sprintf('%g[degC]',T_gas_C),'Main air inlet temperature');
setParam(model,'y_O2_in1',    sprintf('%g',y_O2_in),     'Main air O2 mole fraction');
setParam(model,'P_abs',       sprintf('%g[MPa]',P_abs_MPa), 'Operating absolute pressure');
% derived (Module C of SKILL.md)
setParam(model,'A_side',      '2*pi*R_out*H_bed',        'Gas inlet lateral area');
setParam(model,'A_cross_s',   'pi*(R_out^2-R_in^2)',     'Top annular cross-section area');
setParam(model,'c_C_0',       'rho_b*w_coke_in/0.012[kg/mol]', 'Inlet coke molar concentration');
setParam(model,'c_O2_0',      '(P_abs/(8.314[J/(mol*K)]*T_gas_in1))*y_O2_in1', 'Inlet O2 molar concentration');
setParam(model,'Velocity_Inward', '(Q_gas_std*(1[atm]/P_abs)*(T_gas_in1/293.15[K]))/A_side', 'Outer wall normal air velocity');
setParam(model,'z_velocity',  '-(M_cat)/(rho_b*A_cross_s)', 'Constant-velocity reference (unused)');

fprintf('    H_bed=%.2f m  R_out=%.2f  R_in_top=%.2f  R_in_bot=%.2f\n', H_bed,R_out,R_in_top,R_in_bot);
fprintf('    A_side=%.4f m2   U_in=%.5f m/s   c_O2_0=%.4f mol/m3   c_C_0=%.2f mol/m3\n', ...
        model.param.evaluate('A_side'), model.param.evaluate('Velocity_Inward'), ...
        model.param.evaluate('c_O2_0'), model.param.evaluate('c_C_0'));

%% ===============  B. CONTINUOUS (AREA-CONSERVING) SOLID VELOCITY ======
fprintf('\n[B] variable injection: u_solid_z(z)\n');
v1 = model.variable('var1');
v1.set('R_in_local',   'R_in_bot+(R_in_top-R_in_bot)*(z/H_bed)');
v1.set('A_cross_local','pi*(R_out^2-R_in_local^2)');
v1.set('u_solid_z',    '-(M_cat)/(rho_b*A_cross_local)');
fprintf('    R_in_local    = %s\n', char(v1.get('R_in_local')));
fprintf('    A_cross_local = %s\n', char(v1.get('A_cross_local')));
fprintf('    u_solid_z     = %s\n', char(v1.get('u_solid_z')));
A_top = pi*(R_out^2-R_in_top^2);
A_bot = pi*(R_out^2-R_in_bot^2);
fprintf('    A_top=%.6f m2 -> |u_z,top|=%.6f m/s (%.4f mm/s)\n', A_top, (M_cat_kgh/3600)/(560*A_top), 1e3*(M_cat_kgh/3600)/(560*A_top));
fprintf('    A_bot=%.6f m2 -> |u_z,bot|=%.6f m/s (%.4f mm/s)\n', A_bot, (M_cat_kgh/3600)/(560*A_bot), 1e3*(M_cat_kgh/3600)/(560*A_bot));

%% ============  C. DEACTIVATE CROSS-STAGE / ORPHAN OPERATORS  =========
fprintf('\n[C] deactivating cross-stage coupling operators\n');
% dl.out2 currently uses bndsim1(p) -> must be re-pointed BEFORE op removal
model.physics('dl').feature('out2').set('p0','0[Pa]');
% features that reference cross-stage operators or removed boundaries
offList = {'tds.in2','tds.pc1','tds2.pc1','ht.pc1','ht.pc2','dl.inl2','dl.out1', ...
           'ht.porous1.fluid1.ifl2'};
for i = 1:numel(offList)
    try
        deactivateFeat(model, offList{i});
        fprintf('    deactivated %s\n', offList{i});
    catch err
        fprintf('    WARN could not deactivate %s : %s\n', offList{i}, err.message);
    end
end
% all cross-stage / user-level coupling operators become orphans after the
% geometry swap -> deactivate every non-builder operator (builder_* integrals
% are auto-managed by the physics features and are left untouched)
ctags = model.cpl.tags;
for i = 1:length(ctags)
    ct = char(ctags(i));
    if contains(ct,'builder'), continue; end
    try
        model.cpl(ct).active(false);
        fprintf('    deactivated cpl %s\n', ct);
    catch err
        fprintf('    WARN cpl %s : %s\n', ct, err.message);
    end
end

%% ==================  D. GEOMETRY SURGERY (true removal)  ==============
fprintf('\n[D] geometry: remove two-stage block, build trapezoid pol1\n');
g = model.geom('geom1');
% true removal of the two-stage skeleton (r1,r2,r3 rectangles + ls1,ls2
% inter-stage line segments).  The Finalize node 'fin' is kept (a geometry
% sequence must keep its last feature); it is re-run on the single polygon.
killList = {'ls2','ls1','r3','r2','r1'};
for i = 1:numel(killList)
    try
        g.feature.remove(killList{i});
        fprintf('    removed geometry feature %s\n', killList{i});
    catch err
        fprintf('    WARN remove %s : %s\n', killList{i}, err.message);
    end
end
fprintf('    remaining geometry features: %s\n', char(join(string(g.feature.tags), ', ')));
pol = g.create('pol1','Polygon');
pol.set('type','solid');
pol.set('source','table');
V = [R_in_bot 0; R_out 0; R_out H_bed; R_in_top H_bed];
pol.set('table', V);
pol.label('Yunnan cone bed (pol1)');
g.run;
nB = g.getNBoundaries; nD = g.getNDomains;
fprintf('    new geometry: %d domain(s), %d boundary(ies)\n', nD, nB);
if nD ~= 1 || nB ~= 4
    error('geometry rebuild failed: expected 1 domain / 4 boundaries, got %d/%d', nD, nB);
end

%% ==================  E. BOUNDARY IDENTIFICATION  ======================
fprintf('\n[E] boundary re-identification by coordinate bounding box\n');
bGasOut = 0; bCatOut = 0; bCatIn = 0; bGasIn = 0;
tol = 1e-6;
for b = 1:nB
    c = mphgetcoords(model,'geom1','boundary',b);
    rmin = min(c(1,:)); rmax = max(c(1,:));
    zmin = min(c(2,:)); zmax = max(c(2,:));
    len  = sum(sqrt(diff(c(1,:)).^2 + diff(c(2,:)).^2));
    if abs(zmax) < tol && abs(zmin) < tol
        bCatOut = b; tag = 'BND_CAT_OUT1 (bottom, solid outlet)';
    elseif abs(zmin-H_bed) < tol && abs(zmax-H_bed) < tol
        bCatIn = b;  tag = 'BND_CAT_IN1  (top, solid inlet)';
    elseif abs(rmin-R_out) < tol && abs(rmax-R_out) < tol
        bGasIn = b;  tag = 'BND_GAS_IN1  (outer screen, gas inlet)';
    else
        bGasOut = b; tag = 'BND_GAS_OUT1 (inner cone, gas outlet)';
    end
    fprintf('    Boundary %d: r[%.3f,%.3f] z[%.3f,%.3f] L=%.3f  -> %s\n', ...
            b, rmin,rmax,zmin,zmax,len, tag);
end
if any([bGasOut bCatOut bCatIn bGasIn] == 0)
    error('boundary identification failed');
end
fprintf('    MAP: gasOut=%d catOut=%d catIn=%d gasIn=%d\n', bGasOut, bCatOut, bCatIn, bGasIn);
allB = 1:nB;
solidWalls = setdiff(allB, [bCatIn bCatOut]);    % inner cone + outer screen
gasWalls   = setdiff(allB, [bGasIn bGasOut]);    % top + bottom

%% ==========  F. FOUR-LAYER EXPLICIT RE-ANCHORING  =====================
fprintf('\n[F] four-layer re-anchoring\n');
% ---- layer 1: material (porous bed) ----------------------------------
model.material('pmat2').selection.set([1]);
fprintf('    material pmat2 -> [1]  (mat1 stays [] : gas reference)\n');

% ---- layer 2: parent physics + level-2 reaction features -------------
% NOTE: only the PARENT physics domain sets are writable; the inheriting
% children (dl.porous1, ht.porous1, tds/tds2.cdm1) are locked by COMSOL and
% update automatically.  Never call selection.set on them.
setSel(model,'dl');
setSel(model,'tds');
setSel(model,'tds2');
setSel(model,'ht');

% dl : Darcy
dl = model.physics('dl');
dl.feature('inl1').selection.set([bGasIn]);   dl.feature('inl1').set('U0','Velocity_Inward');
dl.feature('out2').selection.set([bGasOut]);  dl.feature('out2').set('p0','0[Pa]');
% dl.nf1 is an auto-managed "remaining boundaries" node (selection locked by
% COMSOL).  It re-derives itself to {catIn, catOut} after the geometry swap.
dl.feature('init1').set('p','0[Pa]');
% gas density / viscosity at the true operating pressure (P_abs) instead of 1 atm
% (fluid1 is a child of dl.porous1)
dl.feature('porous1').feature('fluid1').set('minput_pressure','P_abs');
dl.feature('porous1').feature('fluid1').set('minput_pressure_src','userdef');
fprintf('    dl  : inl1->%d  out2->%d  nf1->[%s]  p0=0[Pa]\n', bGasIn, bGasOut, num2str([bCatIn bCatOut]));

% tds : gas species
tds = model.physics('tds');
tds.feature('reac1').selection.set([1]);      tds.feature('reac1').set('R_c_O2','-rA');
tds.feature('in1').selection.set([bGasIn]);   tds.feature('in1').set('c0','c_O2_0');
tds.feature('out1').selection.set([bGasOut]);
% tds.nflx1 : auto-managed (locked) -> re-derived as {catIn, catOut}
fprintf('    tds : in1->%d  out1->%d  reac1->[1]  nflx1->auto\n', bGasIn, bGasOut);

% tds2 : solid species (pseudo-fluid)
tds2 = model.physics('tds2');
tds2.feature('reac1').selection.set([1]);     tds2.feature('reac1').set('R_c_C','-rA');
tds2.feature('in1').selection.set([bCatIn]);  tds2.feature('in1').set('c0','c_C_0');
tds2.feature('out1').selection.set([bCatOut]);
% tds2.nflx1 : auto-managed (locked) -> re-derived as {gasOut, gasIn}
% area-conserving variable solid velocity (replaces constant z_velocity)
tds2.feature('cdm1').set('u', {'0','0','u_solid_z'});
fprintf('    tds2: in1->%d  out1->%d  reac1->[1]  u={0,0,u_solid_z}\n', bCatIn, bCatOut);

% ht : LTNE porous medium heat transfer
ht = model.physics('ht');
ht.feature('porous1').feature('pm1').feature('hs1').selection.set([1]);
ht.feature('porous1').feature('pm1').feature('hs1').set('Q0','rA*393500[J/mol]');
ht.feature('porous1').feature('pm1').feature('temp1').selection.set([bCatIn]);
ht.feature('porous1').feature('pm1').feature('temp1').set('T0','T_solid_in');
% pm1.ins1 / fluid1.ins1 / ltneb1 are auto-managed (selection locked) and are
% re-derived as "all boundaries not carrying an explicit BC" by COMSOL.
% ---- layer 3: LTNE fluid side (3rd level) -----------------------------
ht.feature('porous1').feature('fluid1').feature('ifl1').selection.set([bGasIn]);
ht.feature('porous1').feature('fluid1').feature('ifl1').set('Tustr','T_gas_in1');
ht.feature('porous1').feature('fluid1').feature('ofl1').selection.set([bGasOut]);
ht.feature('porous1').feature('fluid1').set('minput_pressure','P_abs');
ht.feature('porous1').feature('fluid1').set('minput_pressure_src','userdef');
fprintf('    ht  : hs1->[1]  temp1->%d  (pm1.ins1, fluid1.ins1, ltneb1 = auto)\n', bCatIn);
fprintf('    ht  : ifl1->%d  ofl1->%d  fluid1.ins1->auto  ltneb1->auto\n', bGasIn, bGasOut);

% ---- layer 4 pre-check: static audit of every re-anchored selection ----
fprintf('\n[F2] static audit of selection sets\n');
auditSel(model, {'dl','dl.porous1','dl.inl1','dl.out2','dl.nf1', ...
                 'tds','tds.cdm1','tds.reac1','tds.in1','tds.out1','tds.nflx1', ...
                 'tds2','tds2.cdm1','tds2.reac1','tds2.in1','tds2.out1','tds2.nflx1', ...
                 'ht','ht.porous1','ht.porous1.pm1.hs1','ht.porous1.pm1.temp1','ht.porous1.pm1.ins1', ...
                 'ht.porous1.fluid1.ifl1','ht.porous1.fluid1.ofl1','ht.porous1.fluid1.ins1','ht.ltneb1'});

%% ==================  G. MAPPED MESH (sparse, adaptive)  ===============
fprintf('\n[G] mapped quad mesh\n');
msh = model.mesh('mesh1');
try, msh.feature('edg1').active(false);  fprintf('    edg1 deactivated\n'); catch, end
try, msh.feature('copy1').active(false); fprintf('    copy1 deactivated\n'); catch, end
try, msh.feature('ftri2').active(false); catch, end
try, msh.feature('ftri3').active(false); catch, end
msh.feature('map1').active(true);
msh.feature('map1').selection.set([1]);
msh.feature('size').set('hauto',5);
msh.feature('size').set('custom','on');
hmax = 0.045; hmin = 0.004;
msh.feature('size').set('hmax',sprintf('%g',hmax));
msh.feature('size').set('hmin',sprintf('%g',hmin));
nElem = 0;
for attempt = 1:4
    msh.run;
    nElem = msh.getNumElem;
    fprintf('    attempt %d: hmax=%.4f -> %d elements\n', attempt, hmax, nElem);
    if nElem >= 900 && nElem <= 5000, break; end
    if nElem < 900, hmax = hmax*0.72; else, hmax = hmax*1.35; end
    msh.feature('size').set('hmax',sprintf('%g',hmax));
end

%% =========================  H. SOLVE  ================================
fprintf('\n[H] stationary solve (single runAll)\n');
model.sol('sol1').clearSolution;
try
    model.sol('sol1').feature('s1').feature('se1').set('maxsegiter',200);
catch err, fprintf('    maxsegiter: %s\n', err.message); end
try
    model.sol('sol1').feature('s1').feature('se1').feature('ssDef').set('subdamp',0.8);
catch err, fprintf('    subdamp: %s\n', err.message); end
% physical lower bound c>=0 for both species (the mother model only limited c_C)
try
    ll = model.sol('sol1').feature('s1').feature('se1').feature('ll1');
    nOld = numel(strsplit(strtrim(char(ll.get('lowerlimit'))), ' '))/2;
    ll.setIndex('lowerlimit', 'comp1.c_O2', nOld, 0);
    ll.setIndex('lowerlimit', '0',         nOld, 1);
    fprintf('    lower limits now: [%s]\n', char(ll.get('lowerlimit')));
catch err
    fprintf('    lowerlimit update failed: %s\n', err.message);
end
tSolve = tic;
model.sol('sol1').runAll;
tSolveSec = toc(tSolve);
fprintf('    solve done in %.1f s\n', tSolveSec);
dofs = 0;
try
    dofs = length(model.sol('sol1').getU);
catch err
    fprintf('    getU: %s\n', err.message);
end
fprintf('    nElem=%d  dofs(getU)=%d\n', nElem, dofs);

%% ====================  I. FIELD EXTRACTION  ==========================
fprintf('\n[I] field extraction\n');
[eTs, nTs]  = evalField(model, {'ht.porous.pm.T','comp1_ht_porous_pm_T','Ts'});
[eTf, nTf]  = evalField(model, {'ht.porous.fluid.T','comp1_ht_porous_fluid_T','T'});
[eC,  nC]   = evalField(model, {'mass_frac_C'});
[eO2, nO2]  = evalField(model, {'c_O2'});
[eP,  nP]   = evalField(model, {'p'});
[eU,  nU]   = evalField(model, {'u_solid_z'});
fprintf('    expressions: Ts=%s  Tf=%s  coke=%s  cO2=%s  p=%s  uz=%s\n', nTs,nTf,nC,nO2,nP,nU);

%% ====================  J. FIVE VERIFICATION GATES  ===================
fprintf('\n[J] verification gates\n');
gate = struct('name',{},'value',{},'pass',{},'detail',{});

% ---- gate 1: mesh / solution integrity
finiteOK = all(isfinite(eTs.d1)) && all(isfinite(eTf.d1)) && all(isfinite(eC.d1)) && ...
           all(isfinite(eO2.d1)) && all(isfinite(eP.d1)) && all(isfinite(eU.d1));
nNodes  = numel(eTs.d1);
dofEst  = 5*nNodes;                     % 5 dependent fields (p, c_O2, c_C, Tf, Ts)
dofVal  = dofs;  if dofVal <= 0, dofVal = dofEst; end
g1 = (nElem > 0) && (dofVal > 10000) && finiteOK && (dofs > 0);
gate(end+1) = mkGate('G1 mesh/solution integrity', dofVal, g1, ...
    sprintf('nElem=%d, DOF(getU)=%d, field nodes=%d, allFinite=%d', nElem, dofs, nNodes, finiteOK));

% ---- gate 2: area-conserving solid velocity
dTop = mpheval(model, nU, 'selection', bCatIn,  'edim', 1);
dBot = mpheval(model, nU, 'selection', bCatOut, 'edim', 1);
uTop = mean(abs(dTop.d1)); uBot = mean(abs(dBot.d1));
ratioMeas = uTop/uBot;
ratioTheo = A_bot/A_top;
% solid mass flux through each horizontal section (kg/s)
fluxTop = massFlux(dTop, 560);
fluxBot = massFlux(dBot, 560);
g2 = abs(ratioMeas/ratioTheo - 1) < 5e-3 && ...
     abs(fluxTop/(M_cat_kgh/3600) - 1) < 5e-3 && ...
     abs(fluxBot/(M_cat_kgh/3600) - 1) < 5e-3;
gate(end+1) = mkGate('G2 variable-section velocity conservation', ratioMeas, g2, ...
    sprintf('|uz_top|=%.4f mm/s, |uz_bot|=%.4f mm/s, ratio=%.4f (theory %.4f), flux_top=%.1f kg/h, flux_bot=%.1f kg/h (target %.0f)', ...
    1e3*uTop, 1e3*uBot, ratioMeas, ratioTheo, fluxTop*3600, fluxBot*3600, M_cat_kgh));

% ---- gate 3: exothermic temperature rise (LTNE deep binding)
TsMaxC = max(eTs.d1) - 273.15; TsMinC = min(eTs.d1) - 273.15;
TsInC  = mean(mpheval(model,nTs,'selection',bCatIn,'edim',1).d1) - 273.15;
TfMaxC = max(eTf.d1) - 273.15;
TgOutC = mean(mpheval(model,nTf,'selection',bGasOut,'edim',1).d1) - 273.15;
g3 = (TsMaxC >= 505 && TsMaxC <= 515) && (TsInC > 435 && TsInC < 445) && (TfMaxC > 440);
gate(end+1) = mkGate('G3 combustion exotherm (peak Ts)', TsMaxC, g3, ...
    sprintf('Ts_in=%.1f degC, Ts_max=%.1f degC, Tf_max=%.1f degC, Tg_out=%.1f degC', TsInC, TsMaxC, TfMaxC, TgOutC));

% ---- gate 4: decoking / oxygen consumption (level-2 reac1 binding)
cokeOutWt = 100*mean(mpheval(model,nC,'selection',bCatOut,'edim',1).d1);
cokeInWt  = 100*mean(mpheval(model,nC,'selection',bCatIn,'edim',1).d1);
cO2Max    = max(eO2.d1);
cO2Neg    = sum(eO2.d1 < -1e-6);                       % numerical undershoot nodes
posVals   = eO2.d1(eO2.d1 > 1e-3);
cO2PosMin = min(posVals);
cO2Ratio  = cO2Max/cO2PosMin;
cokeProf  = meanByZ(eC, 12)*100;
fprintf('    w_coke(z) profile [wt%%, top->bottom]: %s\n', num2str(flip(cokeProf), '%.4f '));
fprintf('    Ts(z)     profile [degC, top->bottom]: %s\n', num2str(flip(meanByZ(eTs,12)-273.15), '%.2f '));
TsProf    = meanByZ(eTs, 12);
cokeMono  = all(diff(cokeProf) >= -1e-6);   % coke must decay monotonically downward
g4 = (cokeOutWt < 0.10) && (abs(cokeInWt - 3.8) < 0.15) && (cO2Ratio > 2) && cokeMono;
gate(end+1) = mkGate('G4 decoking + O2 consumption', cokeOutWt, g4, ...
    sprintf('w_coke_in=%.3f wt%%, w_coke_out=%.4f wt%%, c_O2 max=%.4f, min(pos)=%.5f (ratio %.1f), negNodes=%d, w_coke(z) monotone=%d', ...
    cokeInWt, cokeOutWt, cO2Max, cO2PosMin, cO2Ratio, cO2Neg, cokeMono));

% ---- gate 5: Darcy pressure drop direction / magnitude
pInMean  = mean(mpheval(model,nP,'selection',bGasIn,'edim',1).d1);
pOutMean = mean(mpheval(model,nP,'selection',bGasOut,'edim',1).d1);
pMax = max(eP.d1); pMin = min(eP.d1);
dPmax = pMax - pMin;                  % total pressure drop (inlet stagnation -> 0 Pa outlet)
dPmean = pInMean - pOutMean;          % boundary-averaged inlet-to-outlet drop
% monotonicity along three horizontal cuts fully inside the annular bed
nViol = 0;
for zc = [0.05, H_bed/2, H_bed-0.05]
    rin = R_in_bot + (R_in_top-R_in_bot)*(zc/H_bed);
    rq  = linspace(rin+0.012, R_out-0.004, 30);
    pv  = interpField(eP, rq, zc*ones(size(rq)));
    nViol = nViol + sum(diff(pv) < -1.0);      % allow <1 Pa numerical noise
end
g5 = (dPmax >= 780 && dPmax <= 860) && (pInMean > pOutMean) && (nViol == 0);
gate(end+1) = mkGate('G5 Darcy pressure drop', dPmax, g5, ...
    sprintf('p_max=%.1f Pa, p_out=%.1f Pa, dP_total=%.1f Pa (mean-inlet dP=%.1f Pa), monotone-violations=%d', ...
    pMax, pOutMean, dPmax, dPmean, nViol));
dP = dPmax;

fprintf('\n    %-46s %-14s %-8s %s\n','GATE','VALUE','RESULT','DETAIL');
for i = 1:numel(gate)
    if gate(i).pass, st = 'PASS'; else, st = 'FAIL'; end
    fprintf('    %-46s %-14.5g %-8s %s\n', gate(i).name, gate(i).value, st, gate(i).detail);
end
allPass = all([gate.pass]);
fprintf('    ALL GATES PASS = %d\n', allPass);

%% ====================  K. 2x3 FIELD MONTAGE  =========================
fprintf('\n[K] rendering 2x3 cone field montage\n');
pngFile = fullfile(thisDir,'yunnan_cone_fields.png');
makeMontage(eTs,eTf,eC,eO2,eP,eU, H_bed,R_out,R_in_top,R_in_bot, pngFile, dP, TsMaxC, cokeOutWt);
fprintf('    written %s\n', pngFile);
% automatic "no blank panel" self-check of the rendered montage
try
    img = imread(pngFile);
    [ih, iw, ~] = size(img);
    gray = double(rgb2gray(img));
    fprintf('    png %dx%d px\n', iw, ih);
    rows = round([0.06 0.52 0.98]*ih);
    cols = round([0.00 0.335 0.668 1.0]*iw);
    for r = 1:2
        for c = 1:3
            blk = gray(rows(r)+1:rows(r+1), max(1,cols(c))+1:min(iw,cols(c+1)));
            nw = mean(blk(:) < 235);
            fprintf('      tile(%d,%d): std=%6.1f  non-white=%4.1f%%\n', r, c, std(blk(:)), 100*nw);
        end
    end
catch err
    fprintf('    png self-check skipped: %s\n', err.message);
end

%% ====================  L. CLEAN ARCHIVE  =============================
fprintf('\n[L] cleaning stale plot groups and saving model\n');
rtags = model.result.tags;
for i = 1:length(rtags)
    try
        model.result.remove(char(rtags(i)));
        fprintf('    removed result group %s\n', char(rtags(i)));
    catch err
        fprintf('    WARN remove %s : %s\n', char(rtags(i)), err.message);
    end
end
mphFile = fullfile(thisDir,'yunnan_cone_solved.mph');
mphsave(model, mphFile);
fprintf('    written %s\n', mphFile);

% ---- summary block ---------------------------------------------------
fprintf('\n===== SUMMARY =====\n');
fprintf('nElem            = %d\n', nElem);
fprintf('DOF (getU)       = %d\n', dofs);
fprintf('field nodes      = %d\n', nNodes);
fprintf('solve time       = %.1f s\n', tSolveSec);
fprintf('total wall time  = %.1f s\n', toc(tStartAll));
fprintf('u_top/u_bot      = %.5f (theory %.5f)\n', ratioMeas, ratioTheo);
fprintf('Ts_max           = %.2f degC\n', TsMaxC);
fprintf('w_coke_out       = %.4f wt%%\n', cokeOutWt);
fprintf('dP               = %.1f Pa\n', dP);
fprintf('ALL GATES PASS   = %d\n', allPass);

diary off;
fprintf('DONE\n');
exit;

%% ======================= local helpers ==============================
function setParam(model, name, value, descr)
    model.param.set(name, value);
    try, model.param.descr(name, descr); catch, end
end

function feat = getFeat(model, path)
    % resolve a dotted physics path to its feature node
    parts = strsplit(path, '.');
    node = model.physics(parts{1});
    for i = 2:numel(parts)
        node = node.feature(parts{i});
    end
    feat = node;
end

function deactivateFeat(model, path)
    parts = strsplit(path, '.');
    node = model.physics(parts{1});
    for i = 2:numel(parts)-1
        node = node.feature(parts{i});
    end
    node.feature(parts{end}).active(false);
end

function setSel(model, path)
    % apply selection [1] at the given physics (or sub-physics) path
    parts = strsplit(path, '.');
    node = model.physics(parts{1});
    for i = 2:numel(parts)
        node = node.feature(parts{i});
    end
    node.selection.set([1]);
end

function auditSel(model, paths)
    for i = 1:numel(paths)
        try
            node = getFeat(model, paths{i});
            dn = node.selection.dimension;
            ents = node.selection.entities(dn);
            fprintf('    %-34s dim %d  sel [%s]\n', paths{i}, dn, num2str(ents'));
        catch err
            fprintf('    %-34s <audit failed: %s>\n', paths{i}, err.message);
        end
    end
end

function [d, used] = evalField(model, candidates)
    d = []; used = '';
    for i = 1:numel(candidates)
        try
            d = mpheval(model, candidates{i}, 'edim', 2);
            used = candidates{i};
            return;
        catch
        end
    end
    error('no valid expression among: %s', strjoin(candidates, ' | '));
end

function q = massFlux(d, rho_b)
    % integrate rho_b*|u_z| over a horizontal annular section: 2*pi*int rho*u*r dr
    [r, idx] = sort(d.p(1,:));
    v = abs(d.d1(idx));
    q = trapz(r, 2*pi*r(:).*rho_b.*v(:));
end

function vq = interpField(vals, rq, zq)
    % vals struct from mpheval (p, d1)
    F = scatteredInterpolant(vals.p(1,:)', vals.p(2,:)', vals.d1(:), 'linear', 'nearest');
    vq = F(rq(:), zq(:));
end

function m = meanByZ(d, nb)
    % z-binned mean of a 2D field (horizontal-section averaged profile)
    z = d.p(2,:); v = d.d1;
    edges = linspace(min(z), max(z), nb+1);
    m = nan(1,nb);
    for i = 1:nb
        s = (z >= edges(i)) & (z < edges(i+1));
        if i == nb, s = (z >= edges(i)) & (z <= edges(i+1)); end
        if any(s), m(i) = mean(v(s)); end
    end
end

function g = mkGate(name, value, pass, detail)
    g = struct('name',name,'value',value,'pass',logical(pass),'detail',detail);
end
function makeMontage(eTs,eTf,eC,eO2,eP,eU, H,Rout,Rtop,Rbot, pngFile, dP, TsMaxC, cokeOutWt)
    fields = {eTs,   eTf,   eC,      eO2,   eP,   eU};
    titles = {'(a) Solid temperature T_s [\circC]', ...
              '(b) Gas temperature T_f [\circC]', ...
              '(c) Coke mass fraction w_{coke} [wt%]', ...
              '(d) Oxygen concentration c_{O2} [mol/m^3]', ...
              '(e) Bed gauge pressure p [Pa]', ...
              '(f) Solid downward velocity |u_z| [mm/s]'};
    conv   = {@(v) v-273.15, @(v) v-273.15, @(v) v*100, @(v) v, @(v) v, @(v) -v*1e3};
    units  = {'\circC','\circC','wt%','mol/m^3','Pa','mm/s'};
    f = figure('Visible','off','Color','w','Position',[50 50 1450 980]);
    tl = tiledlayout(f,2,3,'Padding','compact','TileSpacing','compact');
    Rg = linspace(0.62, 1.32, 160);
    Zg = linspace(0, H, 420);
    [RR,ZZ] = meshgrid(Rg,Zg);
    RinZ = Rbot + (Rtop-Rbot)*(ZZ/H);
    outside = (RR > Rout+1e-6) | (RR < RinZ-1e-6);
    for k = 1:6
        ax = nexttile(tl);
        F = scatteredInterpolant(fields{k}.p(1,:)', fields{k}.p(2,:)', fields{k}.d1(:), 'linear','nearest');
        VV = conv{k}(F(RR,ZZ));
        VV(outside) = NaN;
        contourf(RR,ZZ,VV,32,'LineStyle','none');
        hold on;
        plot([Rout Rout Rtop Rbot Rout],[0 H H 0 0],'k-','LineWidth',1.4);   % real cone outline
        plot([Rbot Rbot],[0 H],'k:','LineWidth',0.8);
        hold off;
        colormap(ax, parula(256));
        cb = colorbar(ax); cb.Label.String = units{k}; cb.FontSize = 8;
        xlim([0.62 1.32]); ylim([0 H]);
        daspect(ax,[1 5 1]);
        title(ax, titles{k}, 'FontSize', 10, 'FontWeight','bold');
        xlabel(ax,'r [m]','FontSize',8); ylabel(ax,'z [m]','FontSize',8);
        ax.FontSize = 8; ax.Box = 'on';
        if k == 1
            % flow topology annotation (only on the first panel to stay readable)
            text(1.315, H*0.985, 'air in \rightarrow', 'HorizontalAlignment','right', ...
                 'FontSize',7, 'FontWeight','bold', 'Color',[0 0 0.65]);
            text(0.665, H*0.52, 'gas out (p=0)', 'Rotation',90, ...
                 'FontSize',7, 'FontWeight','bold', 'Color',[0.6 0 0]);
            text(1.315, H*0.02, 'catalyst out \downarrow', 'HorizontalAlignment','right', ...
                 'FontSize',7, 'FontWeight','bold', 'Color',[0 0.42 0]);
            text(1.045, H*0.985, '\downarrow catalyst in', 'HorizontalAlignment','left', ...
                 'FontSize',7, 'FontWeight','bold', 'Color',[0 0.42 0]);
        end
        v = VV(isfinite(VV));
        t = sprintf('max %.4g / min %.4g %s', max(v), min(v), units{k});
        if k == 1
            t = sprintf('%s   (peak %.1f \\circC)', t, TsMaxC);
        elseif k == 3
            t = sprintf('%s   (outlet %.4f wt%%)', t, cokeOutWt);
        elseif k == 5
            t = sprintf('%s   (\\DeltaP %.0f Pa)', t, dP);
        end
        text(ax, 0.02, 0.015, t, 'Units','normalized', 'FontSize',7.5, ...
             'BackgroundColor',[1 1 1], 'VerticalAlignment','bottom');
    end
    title(tl, sprintf(['Yunnan single-stage inner-cone regenerator  ', ...
          '(r-z axisymmetric, H=%.2f m, R_{out}=%.2f m, R_{in}: %.2f->%.2f m, z-axis compressed 5x)'],H,Rout,Rbot,Rtop), ...
          'FontSize',12,'FontWeight','bold');
    exportgraphics(f, pngFile, 'Resolution', 180);
    close(f);
end
